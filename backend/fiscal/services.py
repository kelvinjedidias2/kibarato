"""Operações de domínio; sem emissão de documento fiscal ou cálculo de recolhimento."""
from decimal import Decimal, ROUND_HALF_UP
from zoneinfo import ZoneInfo
from django.core.exceptions import ValidationError
from django.db import transaction
from stores.models import Store
from .models import FiscalEstablishment, FiscalRegimeVersion, OfferTaxVersion, TaxReference, OrderFiscalContext, LineFiscalContext

CENT = Decimal("0.01")


def effective_version(queryset, day):
    # Escolher a versão mais recente válida na data, não simplesmente a última cadastrada.
    return queryset.filter(valid_from__lte=day).order_by("-valid_from").first()


def reference_for(day):
    references = list(TaxReference.objects.filter(valid_from__lte=day, valid_until__gte=day)[:2])
    return references[0] if len(references) == 1 else None


@transaction.atomic
def append_version(obj, store_id, queryset):
    # Serializa a inclusão por filial; não altera histórico ou versões anteriores.
    Store.objects.select_for_update().get(pk=store_id)
    latest = queryset.order_by("-valid_from").first()
    if latest and obj.valid_from <= latest.valid_from:
        raise ValidationError("A nova vigência precisa ser posterior à última cadastrada.")
    obj.full_clean()
    obj.save(force_insert=True)
    return obj


def configuration(store, offer, day):
    if offer.store_id != store.pk:
        raise ValidationError("Oferta de outra filial.")
    identity = FiscalEstablishment.objects.filter(store=store).first()
    regime = effective_version(identity.regimes, day) if identity else None
    classification = effective_version(offer.tax_versions, day)
    reference = reference_for(day)
    return identity, regime, classification, reference


def simulate(*, store, offer, day, base):
    """Cálculo didático com base externa explícita (sem reconstruir base da venda)."""
    if not isinstance(base, Decimal) or not base.is_finite() or not 0 <= base <= Decimal("999999999999.99"):
        raise ValidationError("Base inválida.")
    identity, regime, classification, reference = configuration(store, offer, day)
    if not regime or not regime.reviewed or not classification or not classification.reviewed:
        raise ValidationError("Configuração ausente ou pendente de revisão.")
    if regime.regime not in (FiscalRegimeVersion.Regime.REAL, FiscalRegimeVersion.Regime.PRESUMED, FiscalRegimeVersion.Regime.HYBRID):
        raise ValidationError("Regime não coberto pela simulação de IBS/CBS regular.")
    # Até homologar as regras regionais, não produzir estimativa potencialmente enganosa.
    if regime.special_treatment or regime.suframa or identity.uf == "RR":
        raise ValidationError("Operação regional/especial: cálculo manual necessário nesta versão.")
    if not reference or classification.treatment == OfferTaxVersion.Treatment.MANUAL:
        raise ValidationError("Não há referência única ou tratamento suportado para esta vigência.")
    factor = {"standard":Decimal("1"), "reduced":Decimal("0.4"), "zero":Decimal("0")}.get(classification.treatment)
    if factor is None:
        raise ValidationError("Tratamento não suportado.")
    def amount(rate):
        return (base * rate * factor / Decimal("100")).quantize(CENT, rounding=ROUND_HALF_UP)
    cbs, state, city = (amount(reference.cbs), amount(reference.ibs_state), amount(reference.ibs_city))
    return {"cbs":cbs, "ibs_state":state, "ibs_city":city, "total":cbs+state+city, "reference":reference.code,
            "notice":"Simulação parcial, sem ICMS, IS, créditos ou determinação da base legal."}


@transaction.atomic
def capture_order_context(order):
    """Salvar dados vigentes na venda, sem inferir que preço bruto é base tributável."""
    if OrderFiscalContext.objects.filter(order=order).exists():
        return
    identity = FiscalEstablishment.objects.filter(store=order.store).first()
    day = order.created_at.astimezone(ZoneInfo(identity.timezone_name)).date() if identity else None
    regime = effective_version(identity.regimes, day) if day else None
    reference = reference_for(day) if day else None
    header = {"status":"pending_fiscal_validation", "notice":"Registro de contexto; sem cálculo ou validade fiscal.",
              "identity": {"cnpj":identity.cnpj,"uf":identity.uf,"municipality":identity.municipality_code,
                           "timezone":identity.timezone_name,"legal_name":identity.legal_name,
                           "state_registration":identity.state_registration} if identity else None,
              "regime": {"version":regime.pk,"valid_from":str(regime.valid_from),"regime":regime.regime,
                         "reviewed":regime.reviewed,"suframa":regime.suframa,
                         "special_treatment":regime.special_treatment,"review_note":regime.review_note} if regime else None,
              "reference":{"code":reference.code,"cbs":str(reference.cbs),"ibs_state":str(reference.ibs_state),
                           "ibs_city":str(reference.ibs_city),"source":reference.source} if reference else None}
    OrderFiscalContext.objects.create(order=order, local_date=day, payload=header)
    for line in order.lines.select_related("offer"):
        rule = effective_version(line.offer.tax_versions, day) if day else None
        payload = {"status":"pending_fiscal_validation","classification":None}
        if rule:
            payload["classification"] = {"version":rule.pk,"valid_from":str(rule.valid_from),
                "ncm":rule.ncm,"gtin":rule.gtin,"cest":rule.cest,"cst":rule.cst,"cclass":rule.cclass,
                "treatment":rule.treatment,"reviewed":rule.reviewed,"source":rule.source}
        LineFiscalContext.objects.create(line=line, payload=payload)


@transaction.atomic
def capture_inventory(*, store_id, actor):
    """Fotografia do saldo atual; nunca aceita uma data retroativa nem calcula crédito."""
    from django.utils import timezone
    from stores.models import StoreProduct
    from .models import FiscalInventorySnapshot, FiscalInventoryLine

    # Mesma ordem de bloqueio do checkout/movimentação. Não bloqueia outras lojas.
    store = Store.objects.select_for_update().get(pk=store_id)
    offers = list(StoreProduct.objects.select_for_update(of=("self",)).filter(store=store)
                  .select_related("product").prefetch_related("tax_versions").order_by("pk"))
    moment = timezone.now()
    identity = FiscalEstablishment.objects.filter(store=store).first()
    day = moment.astimezone(ZoneInfo(identity.timezone_name)).date() if identity else None
    snapshot = FiscalInventorySnapshot.objects.create(store=store, captured_at=moment,
        local_date=day, cnpj=identity.cnpj if identity else "", captured_by=actor)
    lines = []
    for offer in offers:
        rule = next((v for v in offer.tax_versions.all() if day and v.valid_from <= day), None)
        lines.append(FiscalInventoryLine(snapshot=snapshot, offer=offer, name=offer.product.name,
            quantity=offer.stock, active=offer.active, ncm=rule.ncm if rule else "",
            classification_reviewed=bool(rule and rule.reviewed)))
    FiscalInventoryLine.objects.bulk_create(lines, batch_size=500)
    return snapshot
