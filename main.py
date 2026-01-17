
import asyncio
import sys
import os
import re
import json
import traceback
from datetime import datetime
from pathlib import Path
from core.bitbrowser import get_active_profile_id, open_profile
from core.browser import get_browser, get_all_pages, connect_to_any_browser
from scrapers.base_scraper import BaseScraper
from importers.shopify_uploader import ShopifyUploader

# Detect if running as frozen EXE (PyInstaller)
if getattr(sys, 'frozen', False):
    # Running as compiled EXE
    BASE_DIR = Path(sys.executable).parent
else:
    # Running as script
    BASE_DIR = Path(__file__).parent

# Data directory for saved scrapes
appdata = os.environ.get('APPDATA', os.path.expanduser('~'))
DATA_DIR = Path(appdata) / 'ShopifyBatchTool' / 'data' / 'scraped'
DATA_DIR.mkdir(parents=True, exist_ok=True)

# Global Semaphore for Concurrency
# MUST be 1 to avoid clipboard conflicts when filling description with pyperclip
MAX_CONCURRENT_TASKS = 4

async def process_product_existing_tab(browser, ali_page, page_up, semaphore, task_id):
    """
    Process a single product using EXISTING tabs.
    Scrape (Existing AliExpress Tab) -> Fill (Existing Shopify Tab)
    """
    async with semaphore:
        ali_url = ali_page.url if ali_page else "Unknown"
        print(f"\n[{task_id}] 🚀 Starting Product: {ali_url[:50]}...")
        try:
            # 1. Bring existing Shopify tab to front
            try:
                await page_up.bring_to_front()
            except:
                print(f"[{task_id}] ⚠️ Could not bring Shopify tab to front (maybe closed?)")

            # 2. Init Uploader with Shopify page
            uploader = ShopifyUploader(page=page_up)
            
            # 3. Init Scraper
            scraper = BaseScraper(browser)
            
            # 4. Scrape from EXISTING AliExpress Tab (no navigation!)
            print(f"[{task_id}] 🕵️ Scraping from existing AliExpress tab...")
            product_data = await scraper.scrape_from_page(ali_page)
            
            if not product_data or product_data.get('error'):
                print(f"[{task_id}] ⚠️ Scraping failed: {product_data.get('error', 'Unknown error')}")
                return

            title = product_data.get('title')
            desc = product_data.get('description')
            # Limit to 3 images as requested
            image_urls = product_data.get('images', [])[:3]

            print(f"[{task_id}] ✅ Scraped: {title[:20] if title else 'No title'}... ({len(image_urls)} images)")

            # 5. Fill Metadata into Existing Shopify Tab
            try:
                await page_up.bring_to_front()
            except: pass
            
            if title:
                await uploader.fill_title(page_up, title)
            if desc:
                await uploader.fill_description(page_up, desc)

            # 6. Stream Images (Download ALL in parallel -> Upload sequentially)
            print(f"[{task_id}] 📸 Processing {len(image_urls)} Images...")
            
            # STEP 1: Download all images in PARALLEL (fast)
            async def download_img(url, idx):
                try:
                    path = await scraper.download_single_image(url)
                    return (idx, path)
                except:
                    return (idx, None)
            
            download_tasks = [download_img(url, i) for i, url in enumerate(image_urls)]
            download_results = await asyncio.gather(*download_tasks)
            
            # Sort by index to maintain order
            download_results.sort(key=lambda x: x[0])
            local_paths = [r[1] for r in download_results if r[1] and os.path.exists(r[1])]
            
            print(f"[{task_id}]    ✅ Downloaded {len(local_paths)}/{len(image_urls)} images")
            
            # STEP 2: Upload sequentially (Shopify UI limitation)
            for i, local_path in enumerate(local_paths):
                print(f"[{task_id}]    ► Uploading {i+1}/{len(local_paths)}...")
                await uploader.upload_single_image(page_up, local_path)

            print(f"[{task_id}] ✨ Product Done! (Both tabs left open)")
            
        except Exception as e:
            print(f"[{task_id}] ❌ Error processing: {e}")
            traceback.print_exc()

async def main():
    print("==================================================")
    print("=== Auto Shopify Batch Tool (Multi-Browser) ===")
    print("==================================================\n")

    # 1. Connect to BitBrowser (Primary)
    print("[Init] Connecting to BitBrowser...")
    browser = None
    try:
        profile_id = await get_active_profile_id()
        if not profile_id:
             profile_id = "85b41668c6374e11be4ef2e89de58016" 
             print(f"Using default profile ID: {profile_id}")
        
        print(f"Opening BitBrowser Profile ID: {profile_id}...")
        ws_endpoint = await open_profile(profile_id) 
        if ws_endpoint:
            print(f"BitBrowser WebSocket: {ws_endpoint}")
            browser = await get_browser(ws_endpoint)
        else:
            print("⚠️ Could not open BitBrowser profile.")
    except Exception as e:
        print(f"⚠️ BitBrowser Connection Warning: {e}")
    
    # 1.1 Connect to other browsers (Chrome, Edge via Debug Port)
    print("[Init] Scanning for other open browsers (Port 9222-9230)...")
    other_browsers = await connect_to_any_browser()
    if other_browsers:
        print(f"✅ Found {len(other_browsers)} other browser instance(s).")
    
    if not browser and not other_browsers:
        print("❌ Critical: No browsers connected (BitBrowser or Local Chrome).")
        print("   Please start BitBrowser OR run Chrome with --remote-debugging-port=9222")
        return

    # 2. Main Loop
    semaphore = asyncio.Semaphore(MAX_CONCURRENT_TASKS)
    
    while True:
        # Scan all tabs from ALL browsers
        print("\n[Scanner] Scanning ALL connected browser tabs...")
        all_pages = await get_all_pages()
        print(f"   ► Scanned {len(all_pages)} total tabs.")
        
        # Filter for AliExpress product tabs
        ali_tabs = []
        for p in all_pages:
            try:
                if "aliexpress.com/item" in p.url:
                    ali_tabs.append(p)
            except: pass
        
        # Filter for Shopify Add Product tabs
        shopify_tabs = []
        for p in all_pages:
            try:
                if "shopify.com" in p.url and "/products/new" in p.url:
                    shopify_tabs.append(p)
            except: pass
        
        print(f"📦 Found {len(ali_tabs)} AliExpress product tab(s)")
        print(f"🛒 Found {len(shopify_tabs)} Shopify 'Add Product' tab(s)")
        
        # Count pending JSON files
        pending_count = 0
        try:
            for f in DATA_DIR.glob("*.json"):
                with open(f, 'r', encoding='utf-8') as fp:
                    if json.load(fp).get('status') == 'pending':
                        pending_count += 1
        except: pass
        
        print("\n==================================================")
        print("👉 Commands:")
        print("   - 'go' → Cào + Upload trực tiếp (cũ)")
        print(f"   - 'scrape' → Cào ALL tabs → Lưu JSON ({pending_count} pending)")
        print("   - 'upload' → Upload từ JSON đã lưu")
        print("   - 'scan' → Rescan tabs")
        print("   - 'exit' → Thoát")
        print("==================================================")
        
        user_input = await asyncio.to_thread(input, "> ")
        user_input = user_input.strip().lower()
        
        if user_input == 'exit':
            break
        if user_input == 'scan':
            continue
        
        # MODE: SCRAPE ALL TABS -> SAVE JSON
        if user_input == 'scrape':
            print("\n🔍 Scanning AliExpress tabs...")
            all_pages = await get_all_pages()
            ali_tabs = [p for p in all_pages if "aliexpress.com/item" in p.url]
            
            if not ali_tabs:
                print("⚠️ Không có tab AliExpress nào!")
                continue
            
            print(f"✅ Found {len(ali_tabs)} tabs. Bắt đầu cào...")
            scraper = BaseScraper(browser)
            saved = 0
            
            for i, page in enumerate(ali_tabs):
                print(f"\n[{i+1}/{len(ali_tabs)}] 🕵️ Scraping: {page.url[:50]}...")
                try:
                    try: await page.bring_to_front()
                    except: pass
                    
                    product = await scraper.scrape_from_page(page)
                    
                    if product and product.get('title'):
                        match = re.search(r'/item/(\d+)', page.url)
                        product_id = match.group(1) if match else f"unknown_{i}"
                        
                        data = {
                            "product_id": product_id,
                            "title": product.get('title', ''),
                            "description": product.get('description', ''),
                            "images": product.get('images', [])[:3],
                            "source_url": page.url,
                            "scraped_at": datetime.now().isoformat(),
                            "status": "pending"
                        }
                        
                        json_path = DATA_DIR / f"{product_id}.json"
                        with open(json_path, 'w', encoding='utf-8') as f:
                            json.dump(data, f, ensure_ascii=False, indent=2)
                        
                        print(f"    ✅ Saved: {json_path.name}")
                        saved += 1
                except Exception as e:
                    print(f"    ❌ Error: {e}")
            
            print(f"\n🎉 Cào xong! Lưu {saved}/{len(ali_tabs)} sản phẩm.")
            print(f"   Gõ 'upload' để upload lên Shopify.")
            continue
        
        # MODE: UPLOAD FROM CACHE
        if user_input == 'upload':
            # Load pending
            pending = []
            for f in DATA_DIR.glob("*.json"):
                try:
                    with open(f, 'r', encoding='utf-8') as fp:
                        data = json.load(fp)
                        if data.get('status') == 'pending':
                            data['_file_path'] = f
                            pending.append(data)
                except: pass
            
            if not pending:
                print("✅ Không có sản phẩm pending nào!")
                continue
            
            print(f"\n📦 Có {len(pending)} sản phẩm pending")
            
            # Scan Shopify tabs
            all_pages = await get_all_pages()
            shopify_tabs = [p for p in all_pages if "shopify.com" in p.url and "/products/new" in p.url]
            
            if not shopify_tabs:
                print("❌ Không có tab Shopify 'Add Product'!")
                continue
            
            print(f"🛒 Có {len(shopify_tabs)} tab Shopify")
            
            scraper = BaseScraper(browser)
            batch_size = len(shopify_tabs)
            batch_num = 0
            
            while pending:
                batch_num += 1
                current_batch = pending[:batch_size]
                
                print(f"\n{'='*50}")
                print(f"📦 BATCH {batch_num} - {len(current_batch)} sản phẩm (PARALLEL)")
                print(f"{'='*50}")
                
                # PARALLEL UPLOAD - Process all tabs simultaneously
                async def upload_single(idx, product_data, shopify_page):
                    file_path = product_data['_file_path']
                    print(f"[{idx+1}] 📤 {product_data.get('title', '')[:35]}...")
                    
                    try:
                        await shopify_page.bring_to_front()
                        uploader = ShopifyUploader(page=shopify_page)
                        
                        if product_data.get('title'):
                            await uploader.fill_title(shopify_page, product_data['title'])
                        if product_data.get('description'):
                            await uploader.fill_description(shopify_page, product_data['description'])
                        
                        # Download & Upload images
                        image_urls = product_data.get('images', [])[:3]
                        if image_urls:
                            dl_tasks = [scraper.download_single_image(url) for url in image_urls]
                            paths = await asyncio.gather(*dl_tasks, return_exceptions=True)
                            for path in paths:
                                if path and isinstance(path, str) and os.path.exists(path):
                                    await uploader.upload_single_image(shopify_page, path)
                        
                        product_data['status'] = 'uploaded'
                        del product_data['_file_path']
                        with open(file_path, 'w', encoding='utf-8') as f:
                            json.dump(product_data, f, ensure_ascii=False, indent=2)
                        print(f"[{idx+1}] ✅ Done!")
                        return True
                        
                    except Exception as e:
                        print(f"[{idx+1}] ❌ Error: {e}")
                        return False
                
                # Run all uploads in parallel
                upload_tasks = [
                    upload_single(i, current_batch[i], shopify_tabs[i])
                    for i in range(len(current_batch))
                ]
                await asyncio.gather(*upload_tasks)
                
                pending = pending[batch_size:]
                
                if pending:
                    print(f"\n⏸️  BATCH {batch_num} DONE! Còn {len(pending)} pending.")
                    print("   👉 Save sản phẩm trên Shopify, mở tab mới")
                    cont = await asyncio.to_thread(input, "   👉 Enter để tiếp, 'q' để dừng: ")
                    if cont.strip().lower() == 'q':
                        break
                    
                    all_pages = await get_all_pages()
                    shopify_tabs = [p for p in all_pages if "shopify.com" in p.url and "/products/new" in p.url]
                    if not shopify_tabs:
                        print("❌ Hết tab Shopify!")
                        break
                    batch_size = len(shopify_tabs)
            
            print("\n🎉 Upload xong!")
            continue
        
        # Mode 1: 'go' - auto pair all tabs (RE-SCAN FIRST)
        if user_input.lower() in ['go', 'start', 'g', 's']:
            # Re-scan tabs ngay trước khi xử lý
            print("\n🔍 Scanning tabs...")
            all_pages = await get_all_pages()
            ali_tabs = [p for p in all_pages if "aliexpress.com/item" in p.url]
            shopify_tabs = [p for p in all_pages if "shopify.com" in p.url and "/products/new" in p.url]
            print(f"📦 Found {len(ali_tabs)} AliExpress | 🛒 {len(shopify_tabs)} Shopify")
            
            pairs_count = min(len(ali_tabs), len(shopify_tabs))
            if pairs_count == 0:
                print("❌ Không có cặp tab nào để xử lý!")
                continue
            
            print(f"\n🚀 Xử lý {pairs_count} sản phẩm (Auto-pair)...")
            
            tasks = []
            for i in range(pairs_count):
                task_id = f"Task-{i+1}"
                ali_page = ali_tabs[i]
                shopify_page = shopify_tabs[i]
                print(f"[{task_id}] Ghép: {ali_page.url[:50]}...")
                
                tasks.append(process_product_existing_tab(browser, ali_page, shopify_page, semaphore, task_id))
                
            await asyncio.gather(*tasks)
            print("\n✅ Batch Completed.")
            continue
        
        # Mode 2: Paste URLs - find matching tabs
        found_urls = re.findall(r'https?://[^\s,]+', user_input)
        urls = [u.strip() for u in found_urls if u.strip()]
        
        if not urls:
            print("⚠️ Không tìm thấy URL hợp lệ. Gõ 'go' để tự động ghép hoặc paste link.")
            continue
        
        if len(urls) > len(shopify_tabs):
            print(f"⚠️ Có {len(urls)} URLs nhưng chỉ có {len(shopify_tabs)} tab Shopify.")
            print(f"   Chỉ xử lý {len(shopify_tabs)} URL đầu tiên.")
            urls = urls[:len(shopify_tabs)]
        
        # Match URLs to existing tabs
        matched_pairs = []
        for url in urls:
            # Extract product ID from URL (e.g., "1005007656096876" from aliexpress.com/item/1005007656096876.html)
            product_id_match = re.search(r'/item/(\d+)', url)
            if not product_id_match:
                print(f"⚠️ Không tìm thấy Product ID trong: {url[:50]}...")
                continue
            
            product_id = product_id_match.group(1)
            
            # Find matching tab
            matched_tab = None
            for tab in ali_tabs:
                if product_id in tab.url:
                    matched_tab = tab
                    break
            
            if matched_tab:
                matched_pairs.append((matched_tab, url))
            else:
                print(f"⚠️ Không tìm thấy tab đã mở cho Product ID: {product_id}")
        
        if not matched_pairs:
            print("❌ Không có URL nào khớp với tab đang mở!")
            continue
        
        print(f"\n🚀 Xử lý {len(matched_pairs)} sản phẩm (URL Match)...")
        
        tasks = []
        for i, (ali_page, url) in enumerate(matched_pairs):
            if i >= len(shopify_tabs):
                break
            task_id = f"Task-{i+1}"
            shopify_page = shopify_tabs[i]
            print(f"[{task_id}] Matched: {url[:50]}...")
            
            tasks.append(process_product_existing_tab(browser, ali_page, shopify_page, semaphore, task_id))
            
        await asyncio.gather(*tasks)
        print("\n✅ Batch Completed.")

if __name__ == "__main__":
    try:
        # if sys.platform == 'win32':
        #      asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nUsing stopped by user.")
    except Exception as e:
        print(f"\nCritical Error: {e}")
        traceback.print_exc()
    finally:
        # Giữ console mở khi chạy từ EXE
        if getattr(sys, 'frozen', False):
            input("\n[Press Enter to exit...]")

