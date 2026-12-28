"""Backups lógicos privados e restauração exclusivamente em destinos novos."""
import argparse
from contextlib import closing, contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import tempfile
from datetime import datetime, timezone

CHUNK = 1024 * 1024
ERP_TABLES = {"profile", "offers", "sales", "sale_items"}


class BackupError(Exception):
    pass


def sha256(path):
    checksum = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(CHUNK), b""):
            checksum.update(block)
    return checksum.hexdigest()


def manifest_path(path):
    return Path(str(path) + ".manifest.json")


def refuse_existing(path):
    if os.path.lexists(path):
        raise BackupError(f"Destino já existe: {path}. Nenhum arquivo será sobrescrito.")


@contextmanager
def staging(destination):
    destination = Path(destination).expanduser()
    destination.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    refuse_existing(destination)
    refuse_existing(manifest_path(destination))
    with tempfile.TemporaryDirectory(dir=destination.parent, prefix=".kibarato-backup-") as temp:
        yield Path(temp) / "data", destination


def publish(temp, destination, kind, source):
    """Publicação sem sobrescrita; o manifesto é a marca de conclusão."""
    info = {"version":1, "kind":kind, "source":source,
            "created_at":datetime.now(timezone.utc).isoformat(),
            "bytes":temp.stat().st_size, "sha256":sha256(temp)}
    metadata = temp.with_name("manifest")
    metadata.write_text(json.dumps(info,indent=2)+"\n",encoding="utf-8")
    if os.name == "posix":
        temp.chmod(0o600)
        metadata.chmod(0o600)
    for path in (temp,metadata):
        with path.open("rb") as handle:
            os.fsync(handle.fileno())
    # Hard link é atômico e falha se o destino existir. Em FS sem suporte, falha fechado.
    try:
        os.link(temp,destination)
        try:
            os.link(metadata,manifest_path(destination))
        except OSError:
            destination.unlink()
            raise
    except OSError as exc:
        raise BackupError("Não foi possível publicar sem sobrescrever. Use um sistema de arquivos local compatível.") from exc
    return info


def verify(path,kind):
    path=Path(path).expanduser()
    try:
        info=json.loads(manifest_path(path).read_text(encoding="utf-8"))
        if (info["version"]!=1 or info["kind"]!=kind or not isinstance(info["source"],str)
                or info["bytes"]!=path.stat().st_size or info["sha256"]!=sha256(path)):
            raise BackupError("Manifesto/checksum divergente.")
    except (OSError,ValueError,KeyError,TypeError) as exc:
        raise BackupError("Backup ou manifesto ausente/inválido.") from exc
    return info


def sqlite_open_readonly(path):
    path=Path(path).expanduser().resolve(strict=True)
    return sqlite3.connect(path.as_uri()+"?mode=ro",uri=True,timeout=10)


def sqlite_check(path):
    try:
        with closing(sqlite_open_readonly(path)) as conn:
            conn.execute("PRAGMA trusted_schema=OFF")
            tables={r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if not ERP_TABLES.issubset(tables):
                raise BackupError("Não é um banco do ERP desktop.")
            if conn.execute("PRAGMA integrity_check").fetchall()!=[("ok",)]:
                raise BackupError("Falha de integridade SQLite.")
            if conn.execute("PRAGMA foreign_key_check").fetchone():
                raise BackupError("Referências inválidas no SQLite.")
            return {table:conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] for table in sorted(ERP_TABLES)}
    except (sqlite3.Error,OSError) as exc:
        raise BackupError("Banco SQLite ausente ou inválido.") from exc


def sqlite_copy(source,temp):
    try:
        with closing(sqlite_open_readonly(source)) as src, closing(sqlite3.connect(temp)) as dst:
            src.backup(dst,pages=128,sleep=0.1)
            # Produzir arquivo autônomo, não depender de -wal/-shm.
            dst.execute("PRAGMA journal_mode=DELETE")
    except (sqlite3.Error,OSError) as exc:
        raise BackupError("Falha ao copiar SQLite.") from exc
    return sqlite_check(temp)


def sqlite_backup(source,destination):
    with staging(destination) as (temp,dest):
        counts=sqlite_copy(source,temp)
        info=publish(temp,dest,"sqlite-erp",Path(source).name)
        return {"manifest":info,"rows":counts}


def sqlite_restore(source,destination):
    # Validação antes e depois da cópia; restauração sempre em arquivo novo.
    verify(source,"sqlite-erp")
    sqlite_check(source)
    with staging(destination) as (temp,dest):
        counts=sqlite_copy(source,temp)
        verify(source,"sqlite-erp")
        info=publish(temp,dest,"sqlite-erp",Path(source).name)
        return {"manifest":info,"rows":counts}


def dbname(name):
    # Nomes simples, sem URI, conninfo, opções CLI ou SQL injetado.
    if not isinstance(name,str) or not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_]{0,62}",name):
        raise BackupError("Nome de banco inválido; use letras, números e sublinhado.")
    return name


class Postgres:
    def __init__(self,user,container=None,compose=False):
        self.user=dbname(user)
        if container and compose:
            raise BackupError("Escolha --container ou --compose.")
        if container and not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}",container):
            raise BackupError("Identificador de container inválido.")
        self.prefix=["docker","exec","-i",container] if container else (
            ["docker","compose","exec","-T","db"] if compose else [])

    def run(self,args,**kwargs):
        try:
            # Não incluir senhas nos argumentos. Native: PGHOST/PGPORT/.pgpass.
            return subprocess.run(self.prefix+args,check=True,**kwargs)
        except (OSError,subprocess.CalledProcessError) as exc:
            raise BackupError("Comando PostgreSQL falhou. Confira cliente, privilégios e conexão.") from exc

    def inspect(self,path):
        with Path(path).open("rb") as handle:
            self.run(["pg_restore","--list"],stdin=handle,stdout=subprocess.DEVNULL)

    def backup(self,source,destination):
        source=dbname(source)
        with staging(destination) as (temp,dest):
            with temp.open("wb") as handle:
                self.run(["pg_dump","--no-password","--username",self.user,"--dbname",source,
                          "--format=custom","--no-owner","--no-acl"],stdout=handle)
            self.inspect(temp)
            return publish(temp,dest,"postgres-custom",source)

    def restore(self,archive,target):
        archive=Path(archive).expanduser()
        target=dbname(target)
        info=verify(archive,"postgres-custom")
        if target==info["source"]:
            raise BackupError("Não restaure no banco de origem; escolha um nome novo.")
        self.inspect(archive)
        # createdb falha se já existir; nenhuma opção --clean, --create ou DROP.
        # Se pg_restore falhar, o novo banco permanece para investigação.
        self.run(["createdb","--no-password","--username",self.user,"--template=template0",target])
        with Path(archive).open("rb") as handle:
            self.run(["pg_restore","--no-password","--username",self.user,"--dbname",target,
                      "--exit-on-error","--single-transaction","--no-owner","--no-acl"],stdin=handle)
        return {"restored_database":target,"source":info["source"]}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    commands=parser.add_subparsers(dest="command",required=True)
    for command in ("sqlite-backup","sqlite-restore"):
        p=commands.add_parser(command)
        p.add_argument("source",type=Path)
        p.add_argument("destination",type=Path)
    p=commands.add_parser("verify")
    p.add_argument("archive",type=Path)
    p.add_argument("--kind",choices=("sqlite-erp","postgres-custom"),required=True)
    for command in ("pg-backup","pg-restore"):
        p=commands.add_parser(command)
        p.add_argument("--user",required=True)
        transport=p.add_mutually_exclusive_group()
        transport.add_argument("--container")
        transport.add_argument("--compose",action="store_true")
        p.add_argument("--database",required=True,help="Origem no backup; novo destino no restore.")
        p.add_argument("--archive",type=Path,required=True)
    args=parser.parse_args()
    try:
        if args.command=="sqlite-backup":
            result=sqlite_backup(args.source,args.destination)
        elif args.command=="sqlite-restore":
            result=sqlite_restore(args.source,args.destination)
        elif args.command=="verify":
            result=verify(args.archive,args.kind)
            if args.kind=="sqlite-erp":
                sqlite_check(args.archive)
        else:
            pg=Postgres(args.user,args.container,args.compose)
            result=pg.backup(args.database,args.archive) if args.command=="pg-backup" else pg.restore(args.archive,args.database)
        print(json.dumps(result,ensure_ascii=False,indent=2))
    except (BackupError,OSError) as exc:
        parser.exit(1,f"Erro: {exc}\n")


if __name__=="__main__":
    main()
