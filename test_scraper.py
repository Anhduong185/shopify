"""
Test Scraper - Kiểm tra Scraper Logic (hỗ trợ cả New Tab & Existing Tab)
+ Batch Scrape -> Save JSON
"""

import asyncio
import sys
import json
import os
import re
from datetime import datetime
from pathlib import Path
from scrapers.base_scraper import BaseScraper
from core.bitbrowser import get_active_profile_id, open_profile
from core.browser import get_browser, get_all_pages, connect_to_any_browser

# Data directory for saved scrapes
appdata = os.environ.get('APPDATA', os.path.expanduser('~'))
DATA_DIR = Path(appdata) / 'ShopifyBatchTool' / 'data' / 'scraped'
DATA_DIR.mkdir(parents=True, exist_ok=True)

async def main():
    print("=" * 60)
    print("=== Test Scraper Ultimate (Fast Scroll & Existing Tabs) ===")
    print("=" * 60)
    
    # 1. Setup Browser Connection - CONNECT TO ALL SOURCES
    print("\n[Init] Connecting to ALL Browsers...")
    browser = None
    
    # Try BitBrowser first
    active_profile_id = await get_active_profile_id()
    if active_profile_id:
        print(f"✅ Found active BitBrowser profile: {active_profile_id}")
        try:
            ws = await open_profile(active_profile_id)
            browser = await get_browser(ws)
        except Exception as e:
            print(f"⚠️ Failed to connect BitBrowser: {e}")

    # ALWAYS try local Chrome/Edge too (even if BitBrowser connected)
    print("🔍 Scanning for Chrome/Edge debug ports (9222+)...")
    others = await connect_to_any_browser()
    if others:
        print(f"✅ Found {len(others)} additional browser(s)")
        if not browser:
            browser = others[0]
    
    if not browser and not others:
        print("❌ No browser found! Please open BitBrowser or Chrome --remote-debugging-port=9222")
        sys.exit(1)

    # 2. Instantiate scraper
    scraper = BaseScraper(browser)
    
    while True:
        print("\n" + "=" * 60)
        print("SELECTOR MODE:")
        print("1. [Paste URL] - Open NEW tab to scrape (Slow)")
        print("2. [Scan Tabs] - Find OPEN AliExpress tabs (Fast)")
        print("3. [Batch Scrape] - Scrape ALL tabs → Save JSON (NEW!)")
        print("q. Quit")
        print("=" * 60)
        
        choice = input("👉 Select (1/2/3/q): ").strip().lower()
        
        if choice == 'q':
            break
        
        # MODE 3: BATCH SCRAPE ALL TABS -> SAVE JSON
        if choice == '3':
            print("\n🔍 Scanning open tabs...")
            all_pages = await get_all_pages()
            ali_tabs = [p for p in all_pages if "aliexpress.com/item" in p.url]
            
            if not ali_tabs:
                print("⚠️ No AliExpress product tabs found!")
                continue
            
            print(f"✅ Found {len(ali_tabs)} AliExpress tabs to scrape")
            confirm = input("👉 Proceed with batch scrape? (y/n): ").strip().lower()
            if confirm != 'y':
                continue
            
            saved_count = 0
            for i, page in enumerate(ali_tabs):
                print(f"\n[{i+1}/{len(ali_tabs)}] 🕵️ Scraping: {page.url[:50]}...")
                
                try:
                    try: await page.bring_to_front()
                    except: pass
                    
                    product = await scraper.scrape_from_page(page)
                    
                    if product and product.get('title'):
                        # Extract product ID from URL
                        match = re.search(r'/item/(\d+)', page.url)
                        product_id = match.group(1) if match else f"unknown_{i}"
                        
                        # Prepare JSON data
                        data = {
                            "product_id": product_id,
                            "title": product.get('title', ''),
                            "description": product.get('description', ''),
                            "images": product.get('images', [])[:3],  # Limit to 3
                            "source_url": page.url,
                            "scraped_at": datetime.now().isoformat(),
                            "status": "pending"
                        }
                        
                        # Save to JSON
                        json_path = DATA_DIR / f"{product_id}.json"
                        with open(json_path, 'w', encoding='utf-8') as f:
                            json.dump(data, f, ensure_ascii=False, indent=2)
                        
                        print(f"    ✅ Saved: {json_path.name}")
                        saved_count += 1
                    else:
                        print(f"    ⚠️ Scrape failed, skipping")
                        
                except Exception as e:
                    print(f"    ❌ Error: {e}")
            
            print(f"\n🎉 Batch complete! Saved {saved_count}/{len(ali_tabs)} products to {DATA_DIR}")
            continue
            
        # MODE 2: Existing Tabs (Optimized Test)
        if choice == '2':
            print("\n🔍 Scanning open tabs...")
            all_pages = await get_all_pages()
            ali_tabs = [p for p in all_pages if "aliexpress.com/item" in p.url]
            
            if not ali_tabs:
                print("⚠️ No AliExpress product tabs found!")
                continue
                
            print(f"✅ Found {len(ali_tabs)} AliExpress tabs:")
            for i, p in enumerate(ali_tabs):
                print(f"   {i+1}. {p.url[:60]}...")
            
            idx_str = input(f"\n👉 Choose tab (1-{len(ali_tabs)}): ").strip()
            if not idx_str.isdigit(): continue
            idx = int(idx_str) - 1
            
            if 0 <= idx < len(ali_tabs):
                target_page = ali_tabs[idx]
                print(f"\n🚀 Testing Optimized Scrape on: {target_page.url[:40]}...")
                
                try:
                    try: await target_page.bring_to_front()
                    except: pass
                    
                    product = await scraper.scrape_from_page(target_page)
                    print_results(product)
                    
                except Exception as e:
                    print(f"💥 Error: {e}")
                    import traceback
                    traceback.print_exc()

        # MODE 1: New Tab (Classic Test)
        elif choice == '1':
            url = input("\n👉 Enter URL: ").strip()
            if not url.startswith('http'): 
                print("Invalid URL")
                continue
                
            print(f"\n🔄 Standard Scraping (New Tab): {url}")
            try:
                product = await scraper.scrape(url)
                print_results(product)
            except Exception as e:
                print(f"💥 Error: {e}")

def print_results(product):
    print("\n" + "-" * 50)
    print("📦 RESULT:")
    print("-" * 50)
    print(f"Title: {product.get('title', 'N/A')}")
    
    imgs = product.get('images', [])
    print(f"Images: {len(imgs)} found")
    
    desc = product.get('description', '')
    print(f"Description Length: {len(desc)} chars")
    
    if desc:
        print("\n📋 Description Preview:")
        print(desc[:300] + "..." if len(desc) > 300 else desc)
    else:
        print("\n⚠️ NO DESCRIPTION FOUND!")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
    except Exception as e:
        print(f"Error: {e}")
