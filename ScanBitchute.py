import bitchute
import re
import sys
import os
import argparse
import pandas as pd

# --- THE CLEANERS ---
def get_seconds(duration_val):
    """Converts 'HH:MM:SS' or 'MM:SS' to total seconds for perfect sorting."""
    parts = list(map(int, re.findall(r'\d+', str(duration_val))))
    if len(parts) == 3: # HH:MM:SS
        return (parts[0] * 3600) + (parts[1] * 60) + parts[2]
    if len(parts) == 2: # MM:SS
        return (parts[0] * 60) + parts[1]
    if len(parts) == 1: # SS
        return parts[0]
    return 0

def extract_val(val):
    """Pulls 'Actual Text' out of {0: 'Actual Text'}."""
    if isinstance(val, dict) and 0 in val:
        return str(val[0])
    return str(val)

def flatten_info(data):
    """Forces Pandas Series or nested Dicts into a clean Python dictionary."""
    if hasattr(data, 'to_dict'):
        data = data.to_dict()
    if isinstance(data, list) and len(data) > 0:
        data = data[0]
    if isinstance(data, dict):
        return {k: extract_val(v) for k, v in data.items()}
    return None

# --- ARGUMENT PARSING ---
parser = argparse.ArgumentParser(description='BitChute Scraper')
parser.add_argument('--search', type=str, help='Search string to look for')
args = parser.parse_args()

# --- THE ENGINE ---
api = bitchute.BitChuteAPI(verbose=False)
LIMIT = 100 
CSV_NAME = "bitchute_results.csv"

print(f"\n{'='*105}")
if args.search:
    print(f" BITChute SEARCH EXPORTER: Searching '{args.search}' (Long -> Short)")
else:
    print(f" BITChute RECENT EXPORTER: Pulling Recent Videos (Long -> Short)")
print(f"{'='*105}")

print("[*] Accessing BitChute feeds...")
if args.search:
    df_raw = api.search_videos(args.search, limit=LIMIT)
else:
    df_raw = api.get_recent_videos(limit=LIMIT)

if not isinstance(df_raw, pd.DataFrame) or df_raw.empty:
    print("[ERROR] No data returned from BitChute.")
    sys.exit()

# Extract IDs while skipping 'header' row
valid_ids = []
for row in df_raw.itertuples():
    v_id = extract_val(row.id)
    if v_id not in ['id', 'video_id', 'description']:
        valid_ids.append(v_id)

print(f"[*] Found {len(valid_ids)} videos. Fetching details...")

full_results = []
for i, v_id in enumerate(valid_ids, 1):
    try:
        raw_info = api.get_video_info(v_id)
        info = flatten_info(raw_info)
        if not info: continue

        dur_str = info.get('duration', '0:00')
        title = info.get('title', 'Unknown Title')
        
        info['sec_key'] = get_seconds(dur_str)
        info['final_id'] = v_id
        info['final_title'] = title
        info['final_dur'] = dur_str
        # FIX: Added the slash and /video/ path
        info['final_url'] = f"https://old.bitchute.com/video/{v_id}/"
        pre_url = f"https://old.bitchute.com/video/{v_id}/"
        full_results.append(info)
        print(f"  [{i}/{len(valid_ids)}] {v_id} | {dur_str:<9} | {title[:40]}... | {pre_url}")
    except Exception as e:
        print(f"  [!] Skip {v_id}: {e}")

# --- THE OUTPUT ---
sorted_vids = sorted(full_results, key=lambda x: x['sec_key'], reverse=True)

print(f"\n{'='*110}")
print(f"{'DURATION':<12} | {'VIDEO ID':<15} | {'TITLE':<45} | {'LINK'}")
print(f"{'-'*110}")

for v in sorted_vids:
    clean_title = (v['final_title'][:42] + '..') if len(v['final_title']) > 42 else v['final_title']
    print(f"{v['final_dur']:<12} | {v['final_id']:<15} | {clean_title:<45} | {v['final_url']}")

# --- SAVE TO CSV (APPEND MODE) ---
if sorted_vids:
    export_df = pd.DataFrame(sorted_vids)
    export_df = export_df[['final_dur', 'final_id', 'final_title', 'final_url']]
    export_df.columns = ['Duration', 'Video ID', 'Title', 'URL']
    
    file_exists = os.path.isfile(CSV_NAME)
    export_df.to_csv(CSV_NAME, mode='a', index=False, header=not file_exists)
    
    print(f"{'-'*110}")
    print(f"SUMMARY: Processed {len(full_results)} videos.")
    print(f"APPENDED TO: {CSV_NAME}")
    print(f"CHAMPION: {sorted_vids[0]['final_dur']} - \"{sorted_vids[0]['final_title']}\"")
print(f"{'='*110}\n")
