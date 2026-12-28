"""ERP demonstrativo com interface Tkinter (biblioteca padrão, sem Chromium)."""
import argparse
import json
from pathlib import Path
from queue import Queue, Empty
from threading import Thread
import tkinter as tk
from tkinter import ttk, messagebox

from .client import API, SyncError
from .storage import LocalERP, money_cents


def brl(cents):
    return f"R$ {cents//100},{cents%100:02d}"


class App:
    def __init__(self,root,db):
        self.root,self.db=root,db
        self.cart={}
        self.busy=False
        self.root.title("KI BARATO — ERP Desktop | Demonstração")
        self.root.geometry("1080x720")
        self.root.minsize(700,520)
        self.status=tk.StringVar(value="Offline — conecte e sincronize quando desejar.")
        self.identity=tk.StringVar()
        self.total=tk.StringVar(value="R$ 0,00")
        self.base=tk.StringVar(value=(db.profile() or {}).get("origin","http://127.0.0.1:8000"))
        self.token=tk.StringVar()
        self.method=tk.StringVar(value="cash")
        self.received=tk.StringVar()
        self.qty=tk.StringVar(value="1")
        self.search=tk.StringVar()
        style=ttk.Style(root)
        if "clam" in style.theme_names():
            style.theme_use("clam")
        style.configure("TButton",padding=6)
        style.configure("Treeview",rowheight=28)
        style.configure("Title.TLabel",font=("TkDefaultFont",16,"bold"))
        style.configure("Total.TLabel",font=("TkDefaultFont",16,"bold"),foreground="#125b3b")
        outer=ttk.Frame(root,padding=14);outer.pack(fill="both",expand=True)
        ttk.Label(outer,text="KI BARATO | ERP Desktop",style="Title.TLabel").pack(anchor="w")
        ttk.Label(outer,textvariable=self.identity).pack(anchor="w",pady=(0,5))
        ttk.Label(outer,text="Demonstração não fiscal • Vendas locais não confirmadas não são vendas do servidor.").pack(anchor="w")
        connection=ttk.LabelFrame(outer,text="Conexão com a central",padding=8);connection.pack(fill="x",pady=8)
        ttk.Label(connection,text="Servidor").grid(row=0,column=0,sticky="w")
        ttk.Entry(connection,textvariable=self.base).grid(row=0,column=1,sticky="ew",padx=5)
        ttk.Label(connection,text="Token").grid(row=1,column=0,sticky="w")
        ttk.Entry(connection,textvariable=self.token,show="*").grid(row=1,column=1,sticky="ew",padx=5)
        connection.columnconfigure(1,weight=1)
        self.sync_button=ttk.Button(connection,text="Sincronizar",command=lambda:self.sync(False))
        self.sync_button.grid(row=0,column=2,padx=4)
        self.retry_button=ttk.Button(connection,text="Reenviar conflitos",command=self.retry)
        self.retry_button.grid(row=1,column=2,padx=4)
        ttk.Label(outer,textvariable=self.status,wraplength=920).pack(anchor="w",pady=4)
        tabs=ttk.Notebook(outer);tabs.pack(fill="both",expand=True)
        sale=ttk.Frame(tabs,padding=8); history=ttk.Frame(tabs,padding=8)
        tabs.add(sale,text="Venda offline");tabs.add(history,text="Fila e histórico")
        sale.columnconfigure(0,weight=1);sale.columnconfigure(1,weight=1);sale.rowconfigure(1,weight=1)
        left=ttk.Frame(sale);left.grid(row=0,column=0,sticky="ew")
        ttk.Label(left,text="Buscar produto").pack(side="left")
        entry=ttk.Entry(left,textvariable=self.search);entry.pack(side="left",fill="x",expand=True,padx=5)
        self.search.trace_add("write",lambda *_:self.refresh_offers())
        ttk.Label(sale,text="Carrinho").grid(row=0,column=1,sticky="w",padx=8)
        self.products=self.tree(sale,("name","price","stock"),("Produto","Preço","Saldo local"))
        self.products.grid(row=1,column=0,sticky="nsew")
        self.basket=self.tree(sale,("name","qty","subtotal"),("Produto","Qtd.","Subtotal"))
        self.basket.grid(row=1,column=1,sticky="nsew",padx=(8,0))
        controls=ttk.Frame(sale);controls.grid(row=2,column=0,sticky="ew",pady=6)
        ttk.Label(controls,text="Quantidade").pack(side="left")
        ttk.Entry(controls,textvariable=self.qty,width=6).pack(side="left",padx=5)
        self.add_button=ttk.Button(controls,text="Adicionar",command=self.add)
        self.add_button.pack(side="left")
        ttk.Button(sale,text="Remover selecionado",command=self.remove).grid(row=2,column=1,sticky="w",padx=8)
        pay=ttk.LabelFrame(sale,text="Pagamento demonstrativo",padding=8);pay.grid(row=3,column=0,columnspan=2,sticky="ew")
        ttk.Label(pay,textvariable=self.total,style="Total.TLabel").grid(row=0,column=0,columnspan=2,sticky="w")
        ttk.Label(pay,text="Método").grid(row=1,column=0,sticky="w")
        ttk.Combobox(pay,textvariable=self.method,values=("cash","pix","card"),state="readonly",width=12).grid(row=1,column=1,sticky="w")
        ttk.Label(pay,text="Dinheiro entregue (somente cash)").grid(row=1,column=2,padx=8)
        ttk.Entry(pay,textvariable=self.received,width=14).grid(row=1,column=3)
        self.record_button=ttk.Button(pay,text="Registrar venda local",command=self.record)
        self.record_button.grid(row=1,column=4,padx=8)
        history.rowconfigure(0,weight=1);history.columnconfigure(0,weight=1)
        self.history=self.tree(history,("date","status","total","id","error"),("Data local (UTC)","Situação","Total","UUID","Observação"))
        self.history.grid(row=0,column=0,sticky="nsew")
        ttk.Label(history,text="Conflitos exigem revisão humana. Nenhum registro é apagado ou modificado automaticamente.").grid(row=1,column=0,sticky="w",pady=8)
        self.refresh()

    @staticmethod
    def tree(parent,cols,labels):
        tree=ttk.Treeview(parent,columns=cols,show="headings",selectmode="browse")
        for col,label in zip(cols,labels):
            tree.heading(col,text=label);tree.column(col,width=100 if col not in ("name","error","id") else 185,minwidth=65)
        return tree

    def refresh_offers(self):
        if not hasattr(self,"products"):
            return
        self.products.delete(*self.products.get_children())
        query=self.search.get().casefold()
        for row in self.db.offers():
            if query in row["name"].casefold():
                self.products.insert("", "end", iid=str(row["id"]),values=(row["name"],brl(row["price_cents"]),row["available"]))

    def refresh_cart(self):
        self.basket.delete(*self.basket.get_children())
        total=0
        for key,item in self.cart.items():
            sub=item["price"]*item["qty"];total+=sub
            self.basket.insert("","end",iid=str(key),values=(item["name"],item["qty"],brl(sub)))
        self.total.set(brl(total))
        return total

    def refresh(self):
        profile=self.db.profile()
        self.identity.set(f'{profile["store_name"]} | Operador: {profile["operator"]} | Caixa: {profile["session_id"] or "fechado"} | Captura: {profile["captured_at"]}' if profile else "Banco local ainda não vinculado.")
        self.refresh_offers();self.refresh_cart()
        self.history.delete(*self.history.get_children())
        labels={"pending":"Pendente","conflict":"Conflito","accepted":"Aceita / saldo antigo","synced":"Sincronizada"}
        for row in self.db.sales():
            p=json.loads(row["payload"]);total=sum(i["quantity"]*i["unit_cents"] for i in p["items"])
            self.history.insert("","end",values=(p["created_at"][:19],labels[row["status"]],brl(total),row["id"],row["error"]))

    def add(self):
        if self.busy:return
        try:
            key=int(self.products.selection()[0]); qty=int(self.qty.get())
            offer=next(r for r in self.db.offers() if r["id"]==key)
            previous=self.cart.get(key,{}).get("qty",0)
            if not 1<=qty<=999 or qty+previous>min(999,offer["available"]):
                raise ValueError("Quantidade superior ao saldo local.")
            if key not in self.cart and len(self.cart)>=30:raise ValueError("Limite de 30 itens.")
            self.cart[key]={"name":offer["name"],"price":offer["price_cents"],"qty":qty+previous}
            self.refresh_cart()
        except (ValueError,IndexError,StopIteration) as exc:
            messagebox.showerror("Carrinho",str(exc) if isinstance(exc,ValueError) else "Selecione um produto.")

    def remove(self):
        if self.basket.selection() and not self.busy:
            self.cart.pop(int(self.basket.selection()[0]),None);self.refresh_cart()

    def record(self):
        if self.busy:return
        try:
            received=money_cents(self.received.get()) if self.method.get()=="cash" else None
            total=self.refresh_cart()
            payload=self.db.record({k:v["qty"] for k,v in self.cart.items()},self.method.get(),received,total)
            self.cart.clear();self.received.set("");self.refresh()
            self.status.set("Venda salva em SQLite; pendente de sincronização. Sem valor fiscal.")
            messagebox.showinfo("Venda local",f'UUID: {payload["id"]}\nTotal: {brl(total)}'+(f'\nTroco: {brl(received-total)}' if received is not None else '')+"\nPendente de confirmação.")
        except (ValueError,SyncError) as exc:
            messagebox.showerror("Venda não registrada",str(exc))

    def retry(self):
        if messagebox.askyesno("Revisão humana","Reenvie somente depois de revisar o conflito com o responsável. O conteúdo original não será alterado. Continuar?"):
            self.sync(True)

    def sync(self,retry):
        if self.busy:return
        if self.cart:
            messagebox.showwarning("Carrinho aberto","Finalize ou remova os itens antes de atualizar preços e estoque.")
            return
        try:api=API(self.base.get(),self.token.get())
        except SyncError as exc:
            messagebox.showerror("Conexão",str(exc));return
        self.busy=True
        for button in (self.sync_button,self.retry_button,self.add_button,self.record_button):button.state(["disabled"])
        self.status.set("Sincronizando...");queue=Queue()
        def work():
            try:queue.put((True,self.db.synchronize(api,retry)))
            except Exception as exc:queue.put((False,str(exc) if isinstance(exc,SyncError) else "Falha local; confira o banco e tente novamente."))
        Thread(target=work,daemon=True).start()
        def poll():
            try:ok,result=queue.get_nowait()
            except Empty:self.root.after(100,poll);return
            self.busy=False
            for button in (self.sync_button,self.retry_button,self.add_button,self.record_button):button.state(["!disabled"])
            self.refresh()
            self.status.set(f'{result["accepted"]} venda(s) confirmada(s). '+(" | ".join(result["notices"]) or "Catálogo atualizado.") if ok else result)
        self.root.after(100,poll)


def main():
    parser=argparse.ArgumentParser(description="ERP demonstrativo KI BARATO")
    parser.add_argument("--db",type=Path,default=Path.home()/".kibarato"/"erp.sqlite3")
    args=parser.parse_args()
    root=tk.Tk();App(root,LocalERP(args.db));root.mainloop()


if __name__=="__main__":
    main()
