"""
Data Cleaning and Normalization Pipeline for LaptopChai.
Ports the notebook's 12-stage cleaning and spec generation logic into a clean, reusable module.
"""

import re
import numpy as np
import pandas as pd


def clean_company(val: str) -> str:
    """Normalize brand/company name."""
    if pd.isna(val):
        return "Other"
    v = str(val).strip()
    brand_map = {
        'acer': 'Acer', 'asus': 'Asus', 'hp': 'HP', 'lenovo': 'Lenovo',
        'dell': 'Dell', 'apple': 'Apple', 'msi': 'MSI', 'samsung': 'Samsung',
        'microsoft': 'Microsoft', 'walton': 'Walton', 'tecno': 'Tecno',
        'smart': 'Smart', 'gigabyte': 'Gigabyte', 'thunderobot': 'Thunderobot',
        'chuwi': 'Chuwi', 'toshiba': 'Toshiba', 'huawei': 'Huawei',
        'xiaomi': 'Xiaomi', 'razer': 'Razer', 'mediacom': 'Mediacom',
        'google': 'Google', 'lg': 'LG', 'fujitsu': 'Fujitsu', 'vero': 'Vero'
    }
    return brand_map.get(v.lower(), v.title())


def clean_product(val: str, company: str) -> str:
    """Normalize product name and strip extraneous company prefixes and specs."""
    if pd.isna(val):
        return "Laptop"
    p = str(val).strip().replace('"', '')
    # Remove leading company duplicate
    p = re.sub(rf'^{re.escape(str(company))}\s+', '', p, flags=re.IGNORECASE).strip()
    # Remove cluttering tags
    p = re.sub(r'\(Certified Refurbished\)', '', p, flags=re.IGNORECASE)
    p = re.sub(r'\d+GB\s+RAM.*', '', p, flags=re.IGNORECASE)
    p = re.sub(r'\d+GB\s+DDR\d.*', '', p, flags=re.IGNORECASE)
    cleaned = p.strip(' -,')
    return cleaned if cleaned else "Laptop"


def clean_typename(val: str, product_name: str = "", gpu: str = "") -> str:
    """Determine standardized laptop type category."""
    text = f"{val} {product_name} {gpu}".lower()
    if any(k in text for k in ['gaming', 'rtx ', 'gtx ', 'legion', 'tuf', 'victus', 'nitro', 'cyborg', 'katana', 'strix', 'omen', 'predator', 'aorus', 'alienware']):
        return "Gaming"
    if any(k in text for k in ['2 in 1', '2-in-1', 'convertible', 'flip', 'x360', 'yoga', 'duo']):
        return "2 in 1 Convertible"
    if any(k in text for k in ['ultrabook', 'zenbook', 'macbook', 'swift', 'surface', 'slim', 'carbon', 'prestige']):
        return "Ultrabook"
    if any(k in text for k in ['workstation', 'zbook', 'precision', 'thinkpad p', 'proart']):
        return "Workstation"
    if any(k in text for k in ['netbook', 'chromebook']):
        return "Netbook"
    return "Notebook"


def clean_inches(val) -> float:
    """Clean screen size in inches."""
    try:
        return round(float(val), 1)
    except Exception:
        return 15.6


def clean_screen_resolution(val: str) -> str:
    """Extract display features (IPS, OLED, Retina, 4K, Touchscreen) and resolution."""
    if pd.isna(val):
        return "Full HD 1920x1080"
    s = str(val).strip()
    res_match = re.search(r'(\d{3,4}\s*[xX×]\s*\d{3,4})', s)
    res = res_match.group(1).lower().replace(' ', '').replace('×', 'x') if res_match else "1920x1080"

    is_ips = bool(re.search(r'\bIPS\b', s, re.IGNORECASE))
    is_touch = bool(re.search(r'\bTouch(?:screen)?\b', s, re.IGNORECASE))
    is_retina = bool(re.search(r'\bRetina\b', s, re.IGNORECASE))
    is_oled = bool(re.search(r'\bOLED\b|\bAMOLED\b', s, re.IGNORECASE))
    is_4k = bool(re.search(r'\b4K\b|\bUHD\b', s, re.IGNORECASE)) or '3840' in res
    is_qhd = bool(re.search(r'\bQHD\b|\b2\.5K\b|\b2\.8K\b|\bWQXGA\b|\b2K\b', s, re.IGNORECASE))

    parts = []
    if is_ips:
        parts.append("IPS Panel")
    if is_retina:
        parts.append("Retina Display")
    elif is_oled:
        parts.append("OLED Display")
    elif is_4k:
        parts.append("4K Ultra HD")
    elif is_qhd:
        parts.append("Quad HD+")
    else:
        if '1920x1080' in res or '1920x1200' in res:
            parts.append("Full HD")

    if is_touch:
        parts.append("/ Touchscreen" if parts else "Touchscreen")

    prefix = " ".join(parts).strip()
    return f"{prefix} {res}".strip() if prefix else f"Full HD {res}"


def clean_cpu(val: str) -> str:
    """Normalize CPU description."""
    if pd.isna(val):
        return "Intel Core i5"
    c = str(val).strip()
    if 'Chipset:' in c or 'CPU:' in c:
        chip_match = re.search(r'Chipset:\s*([^\|]+)', c)
        cpu_match = re.search(r'CPU:\s*([^\|]+)', c)
        chip = chip_match.group(1).strip() if chip_match else "Apple M"
        cores = cpu_match.group(1).strip() if cpu_match else ""
        return f"{chip} {cores}".strip()

    c = c.rstrip(',').strip()
    c = re.sub(r'\s*Processor.*', '', c, flags=re.IGNORECASE)
    c = re.sub(r'\s*,?\s*up to.*', '', c, flags=re.IGNORECASE)
    c = re.sub(r'\s*with NPU.*', '', c, flags=re.IGNORECASE)
    c = re.sub(r'\s*With Max.*', '', c, flags=re.IGNORECASE)
    return c


def clean_ram(val: str) -> str:
    """Extract RAM size in GB."""
    if pd.isna(val):
        return "8GB"
    r = str(val).strip().upper()
    match = re.search(r'(\d+)\s*GB', r)
    return f"{match.group(1)}GB" if match else "8GB"


def clean_memory(val: str) -> str:
    """Extract storage size and technology."""
    if pd.isna(val):
        return "512GB SSD"
    m = str(val).strip()
    match = re.search(r'(\d+(?:GB|TB))\s*(SSD|HDD|Flash Storage)', m, re.IGNORECASE)
    if match:
        stype = "Flash Storage" if match.group(2).upper() == "FLASH STORAGE" else match.group(2).upper()
        return f"{match.group(1)} {stype}"
    return m if m else "512GB SSD"


def clean_gpu(val: str) -> str:
    """Normalize GPU string."""
    if pd.isna(val):
        return "Intel Iris Xe"
    g = str(val).strip()
    g = re.sub(r'\s*Graphics.*', ' Graphics', g, flags=re.IGNORECASE)
    return g


def clean_opsys(val: str, company: str = "") -> str:
    """Normalize operating system."""
    if pd.isna(val):
        return "macOS" if str(company).lower() == "apple" else "Windows 11"
    o = str(val).strip()
    if 'mac' in o.lower() or 'os x' in o.lower() or str(company).lower() == 'apple':
        return "macOS"
    if 'win' in o.lower() and '10' in o:
        return "Windows 10"
    if 'win' in o.lower() or 'copilot' in o.lower():
        return "Windows 11"
    if 'no os' in o.lower() or 'freedos' in o.lower():
        return "No OS"
    if 'linux' in o.lower():
        return "Linux"
    if 'chrome' in o.lower():
        return "Chrome OS"
    return o


def clean_weight(val) -> str:
    """Extract weight in kg."""
    if pd.isna(val):
        return "1.8kg"
    w = str(val).strip().lower()
    match = re.search(r'(\d+(?:\.\d+)?)\s*kg', w)
    return f"{float(match.group(1))}kg" if match else "1.8kg"


def clean_price(val, exchange_rate: float = 130.0) -> float:
    """Convert raw price (e.g. BDT to Euros or parse Euro price)."""
    if pd.isna(val):
        return np.nan
    v = str(val).strip().upper()
    if v in ['TBA', '0', '0.0', 'NULL', 'NONE', 'NAN', '']:
        return np.nan
    clean_str = re.sub(r'[^0-9.]', '', v)
    try:
        price_num = float(clean_str)
        if price_num <= 0:
            return np.nan
        # If scraped price in BDT (typically > 10,000), convert using exchange rate
        if price_num > 5000:
            return round(price_num / exchange_rate, 2)
        return round(price_num, 2)
    except Exception:
        return np.nan


def build_spec_text(row) -> str:
    """Generate synthesized full specification text for embedding."""
    return (
        f"{row['Company']} {row['Product']} | "
        f"Category: {row['TypeName']} | "
        f"Display: {row['Inches']} inch {row['ScreenResolution']} | "
        f"Processor: {row['Cpu']} | "
        f"RAM: {row['Ram']} | "
        f"Storage: {row['Memory']} | "
        f"Graphics: {row['Gpu']} | "
        f"OS: {row['OpSys']} | "
        f"Weight: {row['Weight']} | "
        f"Price: {row['Price_euros']} EUR"
    )


def chunk_laptop_text(spec_text: str, chunk_size: int = 180, overlap: int = 30) -> list:
    """Chunk specification text into overlapping word windows."""
    if not spec_text:
        return []
    words = spec_text.split()
    if len(words) <= chunk_size:
        return [spec_text]
    step = chunk_size - overlap
    chunks = []
    for start in range(0, len(words), step):
        chunk = " ".join(words[start:start + chunk_size])
        chunks.append(chunk)
        if start + chunk_size >= len(words):
            break
    return chunks


def clean_and_merge_datasets(df_public: pd.DataFrame, df_scrapped: pd.DataFrame) -> pd.DataFrame:
    """Clean, standardize, and merge both public and scraped datasets."""
    target_cols = [
        'laptop_ID', 'Company', 'Product', 'TypeName', 'Inches',
        'ScreenResolution', 'Cpu', 'Ram', 'Memory', 'Gpu', 'OpSys', 'Weight', 'Price_euros'
    ]

    # Clean scraped dataset
    df_s = df_scrapped.copy()
    df_s['Price_euros'] = df_s['Price'].apply(lambda x: clean_price(x, exchange_rate=130.0))
    df_s = df_s.dropna(subset=['Price_euros'])
    df_s['Company'] = df_s['Company'].apply(clean_company)
    df_s['Product'] = df_s.apply(lambda r: clean_product(r['Product'], r['Company']), axis=1)
    df_s['TypeName'] = df_s.apply(lambda r: clean_typename(r['TypeName'], r['Product'], r['Gpu']), axis=1)
    df_s['Inches'] = df_s['Inches'].apply(clean_inches)
    df_s['ScreenResolution'] = df_s['ScreenResolution'].apply(clean_screen_resolution)
    df_s['Cpu'] = df_s['Cpu'].apply(clean_cpu)
    df_s['Ram'] = df_s['Ram'].apply(clean_ram)
    df_s['Memory'] = df_s['Memory'].apply(clean_memory)
    df_s['Gpu'] = df_s['Gpu'].apply(clean_gpu)
    df_s['OpSys'] = df_s.apply(lambda r: clean_opsys(r['OpSys'], r['Company']), axis=1)
    df_s['Weight'] = df_s['Weight'].apply(clean_weight)

    if 'laptop_ID' not in df_s.columns:
        df_s['laptop_ID'] = 0

    df_s_cleaned = df_s[target_cols].copy()

    # Align public dataset
    df_p = df_public.copy()
    if 'Price_euros' not in df_p.columns and 'Price' in df_p.columns:
        df_p['Price_euros'] = df_p['Price']

    df_p['Company'] = df_p['Company'].apply(clean_company)
    df_p['Product'] = df_p.apply(lambda r: clean_product(r['Product'], r['Company']), axis=1)
    df_p['TypeName'] = df_p.apply(lambda r: clean_typename(r['TypeName'], r['Product'], r.get('Gpu', '')), axis=1)
    df_p['Inches'] = df_p['Inches'].apply(clean_inches)
    df_p['ScreenResolution'] = df_p['ScreenResolution'].apply(clean_screen_resolution)
    df_p['Cpu'] = df_p['Cpu'].apply(clean_cpu)
    df_p['Ram'] = df_p['Ram'].apply(clean_ram)
    df_p['Memory'] = df_p['Memory'].apply(clean_memory)
    df_p['Gpu'] = df_p['Gpu'].apply(clean_gpu)
    df_p['OpSys'] = df_p.apply(lambda r: clean_opsys(r['OpSys'], r['Company']), axis=1)
    df_p['Weight'] = df_p['Weight'].apply(clean_weight)
    df_p['Price_euros'] = pd.to_numeric(df_p['Price_euros'], errors='coerce')
    df_p = df_p.dropna(subset=['Price_euros'])

    df_p_aligned = df_p[target_cols].copy()

    # Merge
    merged = pd.concat([df_p_aligned, df_s_cleaned], ignore_index=True)
    merged['laptop_ID'] = np.arange(1, len(merged) + 1)
    return merged

