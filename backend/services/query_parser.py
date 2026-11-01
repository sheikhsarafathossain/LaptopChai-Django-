"""
Natural Language Query Parser & Constraint Extractor.
Extracts structured hardware constraints (RAM, Storage, GPU, CPU, Price, Brand, Category, Sort intent)
without needing an LLM call, ensuring deterministic, zero-hallucination metadata filtering.
"""

import re
from typing import Dict, Any, Optional, List


CATEGORY_ALIASES = {
    "gaming": "Gaming",
    "ultrabook": "Ultrabook",
    "notebook": "Notebook",
    "netbook": "Netbook",
    "workstation": "Workstation",
    "convertible": "2 in 1 Convertible",
    "2 in 1": "2 in 1 Convertible",
    "2-in-1": "2 in 1 Convertible"
}

KNOWN_BRANDS = [
    "Acer", "Apple", "Asus", "Chuwi", "Dell", "Fujitsu", "Gigabyte",
    "Google", "HP", "Huawei", "LG", "Lenovo", "MSI", "Mediacom",
    "Microsoft", "Razer", "Samsung", "Smart", "Tecno", "Thunderobot",
    "Toshiba", "Vero", "Walton", "Xiaomi"
]

KNOWN_CATEGORIES = [
    "Gaming", "Netbook", "Notebook", "Ultrabook", "Workstation", "2 in 1 Convertible"
]


def normalize_text(value: Any) -> str:
    """Normalize text for consistent comparison."""
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value).lower().strip())


def normalize_compact(value: Any) -> str:
    """Normalize text removing all non-alphanumeric chars for loose substring matches."""
    return re.sub(r"[^a-z0-9]+", "", normalize_text(value))


def parse_number(value: Any) -> Optional[float]:
    """Parse string number into float, removing commas."""
    if value is None:
        return None
    val_str = str(value).replace(",", "").strip()
    try:
        return float(val_str)
    except Exception:
        return None


def price_to_euros(value: Any, unit: Optional[str]) -> Optional[float]:
    """Convert number with optional 'k' unit (e.g. 1.5k -> 1500)."""
    number = parse_number(value)
    if number is None:
        return None
    if unit and unit.lower() == "k":
        number *= 1000
    return number


def extract_ram_gb(meta: Dict[str, Any]) -> Optional[float]:
    """Extract RAM in GB from metadata dictionary."""
    text = normalize_text(meta.get("ram", ""))
    match = re.search(r"(\d+(?:\.\d+)?)\s*(?:gb|g)\b", text)
    if match:
        return float(match.group(1))
    return None


def extract_storage_gb(meta: Dict[str, Any]) -> Optional[float]:
    """Extract total storage in GB from memory metadata."""
    text = normalize_text(meta.get("memory", ""))
    matches = re.findall(r"(\d+(?:\.\d+)?)\s*(tb|gb)\b", text)
    total_gb = 0.0
    for value, unit in matches:
        number = float(value)
        if unit == "tb":
            number *= 1024
        total_gb += number
    return total_gb if total_gb > 0 else None


def extract_requested_ram(query: str) -> Optional[float]:
    """Extract requested RAM constraint from query."""
    patterns = [
        r"\b(\d+(?:\.\d+)?)\s*gb\s*(?:ram|memory)\b",
        r"\b(\d+(?:\.\d+)?)\s*gb\b"
    ]
    for pattern in patterns:
        match = re.search(pattern, query, re.IGNORECASE)
        if match:
            return float(match.group(1))
    return None


def extract_requested_storage(query: str) -> Optional[float]:
    """Extract requested storage constraint from query."""
    patterns = [
        r"\b(\d+(?:\.\d+)?)\s*(tb|gb)\s*(?:ssd|hdd|nvme|storage)\b",
        r"\b(\d+(?:\.\d+)?)\s*(tb|gb)\s*(?:ssd|hdd|nvme)?\b"
    ]
    ram_match = re.search(r"\b(\d+(?:\.\d+)?)\s*gb\s*(?:ram|memory)\b", query, re.IGNORECASE)
    ram_value = float(ram_match.group(1)) if ram_match else None

    for pattern in patterns:
        match = re.search(pattern, query, re.IGNORECASE)
        if not match:
            continue
        number = float(match.group(1))
        unit = match.group(2).lower()
        if (
            ram_value is not None
            and unit == "gb"
            and number == ram_value
            and not re.search(r"\b(?:ssd|hdd|nvme|storage)\b", match.group(0), re.IGNORECASE)
        ):
            continue
        if unit == "tb":
            return number * 1024
        return number
    return None


def extract_brand(query: str, available_brands: Optional[List[str]] = None) -> Optional[str]:
    """Detect brand from query against known brand names."""
    normalized_query = normalize_text(query)
    brands = available_brands if available_brands else KNOWN_BRANDS
    sorted_brands = sorted(list(brands), key=lambda x: len(str(x)), reverse=True)

    for brand in sorted_brands:
        b_text = normalize_text(brand)
        if not b_text:
            continue
        if re.search(r"\b" + re.escape(b_text) + r"\b", normalized_query, re.IGNORECASE):
            return brand

    aliases = {
        "asus": "Asus", "acer": "Acer", "apple": "Apple", "dell": "Dell",
        "hp": "HP", "lenovo": "Lenovo", "msi": "MSI", "samsung": "Samsung",
        "toshiba": "Toshiba", "huawei": "Huawei", "lg": "LG", "razer": "Razer",
        "microsoft": "Microsoft", "xiaomi": "Xiaomi"
    }
    for alias, brand_name in aliases.items():
        if re.search(r"\b" + re.escape(alias) + r"\b", normalized_query, re.IGNORECASE):
            for b in brands:
                if normalize_text(b) == normalize_text(brand_name):
                    return b
            return brand_name
    return None


def extract_category(query: str, available_categories: Optional[List[str]] = None) -> Optional[str]:
    """Detect category from query."""
    normalized_query = normalize_text(query)
    categories = available_categories if available_categories else KNOWN_CATEGORIES
    sorted_cats = sorted(list(categories), key=lambda x: len(str(x)), reverse=True)

    for cat in sorted_cats:
        c_text = normalize_text(cat)
        if not c_text:
            continue
        if c_text in normalized_query:
            return cat

    for keyword, cat_name in CATEGORY_ALIASES.items():
        if keyword in normalized_query:
            for c in categories:
                if normalize_text(c) == normalize_text(cat_name):
                    return c
            return cat_name
    return None


def extract_gpu(query: str) -> Optional[str]:
    """Extract GPU model or family from query."""
    patterns = [
        r"\b(rtx\s*\d{3,4}(?:\s*ti|\s*super)?)\b",
        r"\b(gtx\s*\d{3,4}(?:\s*ti|\s*super)?)\b",
        r"\b(rx\s*\d{3,4}(?:\s*xt)?)\b",
        r"\b(arc\s*[a-z]?\d{3,4})\b",
        r"\b(radeon\s+[a-z0-9\s]+)\b",
        r"\b(iris\s*(?:xe)?)\b",
        r"\b(integrated graphics)\b"
    ]
    for pattern in patterns:
        match = re.search(pattern, query, re.IGNORECASE)
        if match:
            return re.sub(r"\s+", " ", match.group(1)).strip()
    return None


def extract_cpu(query: str) -> Optional[str]:
    """Extract CPU model or family from query."""
    patterns = [
        r"\b(core\s+i[3579]\s*[-]?\s*\d{3,5}[a-z]*)\b",
        r"\b(i[3579]\s*[-]?\s*\d{3,5}[a-z]*)\b",
        r"\b(core\s+i[3579])\b",
        r"\b(ryzen\s+[3579]\s*\d{3,5}[a-z]*)\b",
        r"\b(ryzen\s+[3579])\b",
        r"\b(m[1-5](?:\s*(?:pro|max|ultra))?)\b",
        r"\b(snapdragon\s+[a-z0-9\s\-]+)\b"
    ]
    for pattern in patterns:
        match = re.search(pattern, query, re.IGNORECASE)
        if match:
            return re.sub(r"\s+", " ", match.group(1)).strip()
    return None


def extract_price_filters(query: str) -> Dict[str, float]:
    """Extract min_price and max_price boundaries."""
    result: Dict[str, float] = {}
    normalized_query = normalize_text(query)

    range_patterns = [
        r"\bbetween\s+([0-9][0-9,]*(?:\.[0-9]+)?)\s*(?:and|to|-)\s*([0-9][0-9,]*(?:\.[0-9]+)?)",
        r"\bfrom\s+([0-9][0-9,]*(?:\.[0-9]+)?)\s*(?:to|-)\s*([0-9][0-9,]*(?:\.[0-9]+)?)",
        r"\b([0-9][0-9,]*(?:\.[0-9]+)?)\s*(?:to|-)\s*([0-9][0-9,]*(?:\.[0-9]+)?)"
    ]
    for pattern in range_patterns:
        match = re.search(pattern, normalized_query, re.IGNORECASE)
        if match:
            first = parse_number(match.group(1))
            second = parse_number(match.group(2))
            if first is not None and second is not None:
                result["min_price"] = min(first, second)
                result["max_price"] = max(first, second)
                return result

    max_patterns = [
        r"(?:under|below|less\s+than|maximum|max|up\s+to|at\s+most|within)\s*(?:€|\$|£)?\s*([0-9][0-9,]*(?:\.[0-9]+)?)\s*(k)?",
        r"(?:budget\s*(?:of|is|:)?|with\s+a\s+budget\s+of)\s*(?:€|\$|£)?\s*([0-9][0-9,]*(?:\.[0-9]+)?)\s*(k)?"
    ]
    for pattern in max_patterns:
        match = re.search(pattern, normalized_query, re.IGNORECASE)
        if match:
            val = price_to_euros(match.group(1), match.group(2))
            if val is not None:
                result["max_price"] = val
                break

    min_patterns = [
        r"(?:over|above|more\s+than|minimum|min|at\s+least)\s*(?:€|\$|£)?\s*([0-9][0-9,]*(?:\.[0-9]+)?)\s*(k)?"
    ]
    for pattern in min_patterns:
        match = re.search(pattern, normalized_query, re.IGNORECASE)
        if match:
            val = price_to_euros(match.group(1), match.group(2))
            if val is not None:
                result["min_price"] = val
                break

    return result


def extract_sort_intent(query: str) -> Optional[str]:
    """Detect price sorting preference from keywords."""
    normalized_query = normalize_text(query)

    descending_keywords = [
        "best", "highest performance", "high performance", "most powerful",
        "powerful", "premium", "expensive", "top end", "top-end", "flagship",
        "maximum performance", "best performing"
    ]
    ascending_keywords = [
        "cheap", "cheapest", "budget", "affordable", "lowest price",
        "least expensive", "low cost"
    ]

    for kw in descending_keywords:
        if kw in normalized_query:
            return "price_desc"
    for kw in ascending_keywords:
        if kw in normalized_query:
            return "price_asc"

    if re.search(r"\bin\s+(?:€|\$|£)?\s*[0-9][0-9,]*(?:\.[0-9]+)?\s*(?:euros?|dollars?|pounds?)?\b", normalized_query, re.IGNORECASE):
        return "price_desc"
    return None


def parse_query_filters(query: str, available_brands: Optional[List[str]] = None, available_categories: Optional[List[str]] = None) -> Dict[str, Any]:
    """Parse all structured filters from a natural language query."""
    filters = extract_price_filters(query)
    brand = extract_brand(query, available_brands)
    if brand:
        filters["brand"] = brand
    cat = extract_category(query, available_categories)
    if cat:
        filters["category"] = cat
    ram = extract_requested_ram(query)
    if ram is not None:
        filters["ram_gb"] = ram
    storage = extract_requested_storage(query)
    if storage is not None:
        filters["storage_gb"] = storage
    gpu = extract_gpu(query)
    if gpu:
        filters["gpu"] = gpu
    cpu = extract_cpu(query)
    if cpu:
        filters["cpu"] = cpu
    sort = extract_sort_intent(query)
    if sort:
        filters["sort"] = sort
    return filters


def metadata_matches(meta: Dict[str, Any], filters: Dict[str, Any]) -> bool:
    """Strict evaluation: return True only if metadata satisfies all query filters."""
    if "brand" in filters:
        if normalize_text(meta.get("company", "")) != normalize_text(filters["brand"]):
            return False

    if "category" in filters:
        if normalize_text(filters["category"]) not in normalize_text(meta.get("type_name", "")):
            return False

    actual_price = parse_number(meta.get("price_euros", 0)) or 0.0
    if "max_price" in filters and actual_price > float(filters["max_price"]):
        return False
    if "min_price" in filters and actual_price < float(filters["min_price"]):
        return False

    if "ram_gb" in filters:
        ram = extract_ram_gb(meta)
        if ram is None or ram < float(filters["ram_gb"]):
            return False

    if "storage_gb" in filters:
        storage = extract_storage_gb(meta)
        if storage is None or storage < float(filters["storage_gb"]):
            return False

    if "gpu" in filters:
        actual_gpu = normalize_compact(meta.get("gpu", ""))
        requested_gpu = normalize_compact(filters["gpu"])
        if requested_gpu not in actual_gpu:
            return False

    if "cpu" in filters:
        actual_cpu = normalize_text(meta.get("cpu", ""))
        requested_cpu = normalize_text(filters["cpu"])
        if normalize_compact(requested_cpu) not in normalize_compact(actual_cpu):
            tokens = [t for t in re.findall(r"[a-z]+\d+", requested_cpu)]
            if tokens:
                if not all(t in normalize_compact(actual_cpu) for t in tokens):
                    return False
            else:
                return False

    return True

