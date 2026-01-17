"""
Upload From Cache - Upload các sản phẩm đã cào từ JSON lên Shopify
"""

import asyncio
import sys
import json
import os
from pathlib import Path
from core.bitbrowser import get_active_profile_id, open_profile
from core.browser import get_browser, get_all_pages, connect_to_any_browser
from scrapers.base_scraper import BaseScraper
from importers.shopify_uploader import ShopifyUploader

# Data directory
appdata = os.environ.get('APPDATA', os.path.expanduser('~'))
DATA_DIR = Path(appdata) / 'ShopifyBatchTool' / 'data' / 'scraped'

async def main():
    print("=" * 60)
    print("=== Upload From Cache (JSON -> Shopify) ===")
    print("=" * 60)
    
    # Check for pending files
    if not DATA_DIR.exists():
        print(f"❌ Data directory not found: {DATA_DIR}")
        print("   Hãy chạy test_scraper.py -> Option 3 để cào data trước!")
        return
    
    json_files = list(DATA_DIR.glob("*.json"))
    if not json_files:
        print("❌ No JSON files found in data/scraped/")
        return
    
    # Load and filter pending
    pending = []
    for f in json_files:
        try:
            with open(f, 'r', encoding='utf-8') as fp:
                data = json.load(fp)
                if data.get('status') == 'pending':
                    data['_file_path'] = f
                    pending.append(data)
        except:
            pass
    
    print(f"\n📦 Found {len(pending)} pending products (of {len(json_files)} total)")
    
    if not pending:
        print("✅ All products have been uploaded!")
        return
    
    for i, p in enumerate(pending):
        print(f"   {i+1}. {p.get('title', 'Unknown')[:50]}...")
    
    confirm = input("\n👉 Upload all pending? (y/n): ").strip().lower()
    if confirm != 'y':
        return
    
    # Connect to browser
    print("\n[Init] Connecting to Browser...")
    browser = None
    
    active_profile_id = await get_active_profile_id()
    if active_profile_id:
        try:
            ws = await open_profile(active_profile_id)
            browser = await get_browser(ws)
        except:
            pass

    if not browser:
        others = await connect_to_any_browser()
        if others:
            browser = others[0]
    
    if not browser:
        print("❌ No browser found!")
        return
    
    # Find Shopify tabs
    print("\n🔍 Scanning for Shopify 'Add Product' tabs...")
    all_pages = await get_all_pages()
    shopify_tabs = [p for p in all_pages if "shopify.com" in p.url and "/products/new" in p.url]
    
    if not shopify_tabs:
        print("❌ No Shopify 'Add Product' tabs found!")
        print("   Hãy mở sẵn các tab Shopify trước!")
        return
    
    print(f"✅ Found {len(shopify_tabs)} Shopify tabs")
    
    # Process in BATCHES (theo số tab Shopify đang mở)
    scraper = BaseScraper(browser)
    batch_size = len(shopify_tabs)  # Thường là 4 theo user
    total_pending = len(pending)
    batch_num = 0
    
    while pending:
        batch_num += 1
        current_batch = pending[:batch_size]
        
        print(f"\n{'='*50}")
        print(f"📦 BATCH {batch_num} - Processing {len(current_batch)}/{total_pending} products")
        print(f"{'='*50}")
        
        for i, product_data in enumerate(current_batch):
            shopify_page = shopify_tabs[i]
            file_path = product_data['_file_path']
            
            print(f"\n[{i+1}/{len(current_batch)}] 📤 Uploading: {product_data.get('title', 'Unknown')[:40]}...")
            
            try:
                await shopify_page.bring_to_front()
                uploader = ShopifyUploader(page=shopify_page)
                
                # Fill title
                title = product_data.get('title')
                if title:
                    await uploader.fill_title(shopify_page, title)
                
                # Fill description
                desc = product_data.get('description')
                if desc:
                    await uploader.fill_description(shopify_page, desc)
                
                # Download & Upload images
                image_urls = product_data.get('images', [])[:3]
                if image_urls:
                    print(f"    📸 Downloading {len(image_urls)} images...")
                    
                    async def download_img(url, idx):
                        try:
                            path = await scraper.download_single_image(url)
                            return (idx, path)
                        except:
                            return (idx, None)
                    
                    download_tasks = [download_img(url, j) for j, url in enumerate(image_urls)]
                    results = await asyncio.gather(*download_tasks)
                    results.sort(key=lambda x: x[0])
                    local_paths = [r[1] for r in results if r[1] and os.path.exists(r[1])]
                    
                    for j, path in enumerate(local_paths):
                        print(f"    ► Uploading image {j+1}/{len(local_paths)}...")
                        await uploader.upload_single_image(shopify_page, path)
                
                # Update status in JSON
                product_data['status'] = 'uploaded'
                del product_data['_file_path']
                with open(file_path, 'w', encoding='utf-8') as f:
                    json.dump(product_data, f, ensure_ascii=False, indent=2)
                
                print(f"    ✅ Done! (marked as uploaded)")
                
            except Exception as e:
                print(f"    ❌ Error: {e}")
                product_data['status'] = 'failed'
                product_data['error'] = str(e)
                del product_data['_file_path']
                with open(file_path, 'w', encoding='utf-8') as f:
                    json.dump(product_data, f, ensure_ascii=False, indent=2)
        
        # Remove processed items from pending
        pending = pending[batch_size:]
        
        if pending:
            print(f"\n{'='*50}")
            print(f"⏸️  BATCH {batch_num} DONE!")
            print(f"   Còn {len(pending)} sản phẩm pending.")
            print(f"   👉 Hãy SAVE {len(current_batch)} sản phẩm trên Shopify")
            print(f"   👉 Mở lại {batch_size} tab 'Add Product' mới")
            print(f"{'='*50}")
            
            cont = input("\n👉 Nhấn Enter để tiếp tục batch tiếp theo (hoặc 'q' để dừng): ").strip().lower()
            if cont == 'q':
                print(f"Đã dừng. Còn {len(pending)} sản phẩm chưa upload.")
                break
            
            # Re-scan Shopify tabs for next batch
            print("\n🔍 Re-scanning Shopify tabs...")
            all_pages = await get_all_pages()
            shopify_tabs = [p for p in all_pages if "shopify.com" in p.url and "/products/new" in p.url]
            
            if not shopify_tabs:
                print("❌ Không tìm thấy tab Shopify 'Add Product'!")
                print(f"   Còn {len(pending)} sản phẩm chưa upload.")
                break
            
            print(f"✅ Found {len(shopify_tabs)} Shopify tabs")
            batch_size = len(shopify_tabs)
    
    print("\n🎉 Upload batch completed!")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n👋 Cancelled")
    except Exception as e:
        print(f"Error: {e}")
