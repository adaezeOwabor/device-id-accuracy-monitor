import os
import random
from datetime import datetime, timedelta

import numpy as np
import pandas as pd

SEED = 42
random.seed(SEED)
np.random.seed(SEED)

NUM_EVENTS = 100_000
START_DATE = datetime(2026, 9, 20)
DAYS = 90

CUSTOMERS = [
    ("cust_01_nordbank", "Fintech", 0.11),
    ("cust_02_paypulse", "Fintech", 0.10),
    ("cust_03_swiftremit", "Fintech", 0.08),
    ("cust_04_acme_pay", "E-Commerce", 0.09),
    ("cust_05_cartly", "E-Commerce", 0.08),
    ("cust_06_luxemarket", "E-Commerce", 0.07),
    ("cust_07_staybook", "Travel", 0.07),
    ("cust_08_flygrid", "Travel", 0.06),
    ("cust_09_cryptonest", "Crypto", 0.06),
    ("cust_10_bitvault", "Crypto", 0.05),
    ("cust_11_cloudhr", "SaaS", 0.05),
    ("cust_12_deskflow", "SaaS", 0.05),
    ("cust_13_betfairx", "Gaming", 0.05),
    ("cust_14_ticketwave", "Ticketing", 0.04),
    ("cust_15_medportal", "Healthcare", 0.04),
]

BROWSERS = [
    ("Chrome", "130", 0.34),
    ("Chrome", "131", 0.22),
    ("Safari", "17.6", 0.14),
    ("Safari", "18.0", 0.10),
    ("Edge", "130", 0.08),
    ("Firefox", "132", 0.07),
    ("Brave", "1.71", 0.05),
]

OS_LIST = ["Windows 11", "macOS 15", "iOS 18", "Android 15", "Linux"]
IP_TYPES = ["residential", "mobile", "corporate", "vpn_proxy", "datacenter"]
IP_WEIGHTS = [0.52, 0.26, 0.09, 0.09, 0.04]


def main():
    os.makedirs("data", exist_ok=True)
    cust_ids = [c[0] for c in CUSTOMERS]
    cust_industries = {c[0]: c[1] for c in CUSTOMERS}
    cust_weights = [c[2] for c in CUSTOMERS]

    browser_labels = [f"{b[0]}|{b[1]}" for b in BROWSERS]
    browser_weights = [b[2] for b in BROWSERS]

    accounts_per_cust = {}
    for cid, _, w in CUSTOMERS:
        n_accts = max(400, int(22000 * w))
        accounts_per_cust[cid] = [
            (f"{cid}_acc_{i:05d}", f"vid_{cid[:7]}_{i:05d}")
            for i in range(n_accts)
        ]

    vpn_collision_vids = [f"vid_vpn_coll_{i:04d}" for i in range(60)]

    records = []
    for req_num in range(1, NUM_EVENTS + 1):
        cid = random.choices(cust_ids, weights=cust_weights, k=1)[0]
        industry = cust_industries[cid]
        acc_id, base_vid = random.choice(accounts_per_cust[cid])

        day_offset = random.randint(0, DAYS - 1)
        sec_offset = random.randint(0, 86399)
        event_ts = START_DATE + timedelta(days=day_offset, seconds=sec_offset)

        b_choice = random.choices(browser_labels, weights=browser_weights, k=1)[0]
        browser, browser_ver = b_choice.split("|")
        os_name = random.choice(OS_LIST)
        ip_type = random.choices(IP_TYPES, weights=IP_WEIGHTS, k=1)[0]
        incognito = 1 if random.random() < 0.12 else 0

        predicted_vid = base_vid
        error_type = "none"
        confidence_score = round(random.uniform(0.92, 0.999), 4)

        roll = random.random()
        if roll < 0.015:
            predicted_vid = f"vid_frag_{req_num:06d}"
            error_type = "false_negative_fragmentation"
            confidence_score = round(random.uniform(0.55, 0.78), 4)
        elif roll < 0.020:
            predicted_vid = random.choice(vpn_collision_vids)
            error_type = "false_positive_collision"
            confidence_score = round(random.uniform(0.60, 0.80), 4)

        if 60 <= day_offset <= 72 and browser == "Safari" and browser_ver == "18.0":
            if random.random() < 0.42:
                predicted_vid = f"vid_safari18_{req_num:06d}"
                error_type = "false_negative_fragmentation"
                confidence_score = round(random.uniform(0.45, 0.72), 4)

        if industry == "Fintech" and ip_type == "vpn_proxy":
            if random.random() < 0.35:
                predicted_vid = random.choice(vpn_collision_vids[:15])
                error_type = "false_positive_collision"
                confidence_score = round(random.uniform(0.62, 0.84), 4)

        if cid == "cust_04_acme_pay" and 40 <= day_offset <= 55 and incognito == 1:
            if random.random() < 0.55:
                predicted_vid = f"vid_acme_inc_{req_num:06d}"
                error_type = "false_negative_fragmentation"
                confidence_score = round(random.uniform(0.48, 0.70), 4)

        if random.random() < 0.004:
            ip_type = None

        records.append(
            {
                "request_id": f"req_{req_num:07d}",
                "event_timestamp": event_ts.strftime("%Y-%m-%d %H:%M:%S"),
                "customer_id": cid,
                "industry": industry,
                "customer_account_id": acc_id,
                "visitor_id": predicted_vid,
                "true_baseline_visitor_id": base_vid,
                "browser": browser,
                "browser_version": str(browser_ver),
                "os": os_name,
                "ip_type": ip_type,
                "incognito": incognito,
                "confidence_score": confidence_score,
                "planted_error_type": error_type,
            }
        )

    df = pd.DataFrame(records)
    output_path = os.path.join("data", "raw_identification_events.csv")
    df.to_csv(output_path, index=False)
    print(f"Generated {len(df):,} rows -> {output_path}")


if __name__ == "__main__":
    main()