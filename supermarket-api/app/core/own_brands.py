"""
Own brands: the store's brand names for own-packed products (Settings > Products).
The first one is the default for new own-packed products.
"""
from typing import Iterable, List, Optional
from sqlalchemy.orm import Session
from app.models.tenant_setting import TenantSetting

OWN_BRANDS_KEY = "own_brands"
DEFAULT_OWN_BRAND = "MF"
MAX_OWN_BRANDS = 20
MAX_BRAND_LENGTH = 30


def clean_brand(name: Optional[str]) -> str:
    return " ".join((name or "").split())


def unique_brands(names: Iterable[Optional[str]]) -> List[str]:
    """Trimmed names, blanks and repeats (any case) left out, order kept"""
    brands, seen = [], set()
    for name in names:
        brand = clean_brand(name)
        if brand and brand.lower() not in seen:
            seen.add(brand.lower())
            brands.append(brand)
    return brands


def parse_own_brands(text: Optional[str]) -> List[str]:
    return unique_brands((text or "").split(",")) or [DEFAULT_OWN_BRAND]


def get_own_brands(db: Session, tenant_id: int) -> List[str]:
    value = db.query(TenantSetting.setting_value).filter(
        TenantSetting.tenant_id == tenant_id,
        TenantSetting.setting_key == OWN_BRANDS_KEY
    ).scalar()
    return parse_own_brands(value)


def match_brand(brand: Optional[str], own_brands: List[str]) -> Optional[str]:
    """The own brand as spelt in settings, or None when it is not one"""
    wanted = clean_brand(brand).lower()
    return next((b for b in own_brands if b.lower() == wanted), None) if wanted else None


def resolve_own_brand(brand: Optional[str], own_brands: List[str],
                      previous_brand: Optional[str] = None) -> str:
    """Brand of an own-packed product: a configured own brand; the brand it already had
    (a brand later removed from settings stays on its products); otherwise the default"""
    matched = match_brand(brand, own_brands)
    if matched:
        return matched
    if previous_brand and clean_brand(brand).lower() == clean_brand(previous_brand).lower():
        return clean_brand(previous_brand)
    return own_brands[0] if own_brands else DEFAULT_OWN_BRAND
