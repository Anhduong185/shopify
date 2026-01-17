
import os
import asyncio

target_file = r'e:\shopiy\importers\shopify_uploader.py'

new_method = r"""    async def upload_single_image(self, page, image_path):
        '''Upload a single image path with Direct Input & Retry Logic'''
        import os
        
        max_retries = 3
        for attempt in range(max_retries):
            try:
                # Wait for any potential spinner to disappear
                await asyncio.sleep(2)
                
                print(f"  [Attempt {attempt+1}] Uploading {os.path.basename(image_path)}...")

                # STRATEGY A: Direct File Input Set (Fastest & Most Reliable)
                try:
                     # Force wait for input to exist in DOM (even if hidden)
                     # Shopify's dropzone always has an associated input
                     input_selector = 'input[type="file"]'
                     # Wait up to 3s for it to be attached
                     try:
                        await page.wait_for_selector(input_selector, state='attached', timeout=3000)
                     except: pass

                     count = await page.locator(input_selector).count()
                     if count > 0:
                         # Use the first one (usually the media upload one)
                         # Set files directly - bypasses clicking "Add" button
                         await page.set_input_files(input_selector, image_path)
                         print("    -> Used direct set_input_files (Success)")
                         await asyncio.sleep(5) 
                         return
                     else:
                         print("    -> No input[type='file'] found.")
                except Exception as e:
                     print(f"    -> Direct input strategy failed: {e}")

                # STRATEGY B: Click Trigger + Expect File Chooser (Fallback)
                async with page.expect_file_chooser(timeout=15000) as fc_info:
                    # Robust Click Logic
                    clicked = await page.evaluate('''() => {
                        // Strategy 1: Visible button with text 'Add' or 'Upload'
                        const btns = Array.from(document.querySelectorAll('button, div[role="button"], [class*="Button"]'));
                        const addBtn = btns.find(b => {
                            const t = b.innerText?.toLowerCase() || '';
                            const a = b.getAttribute('aria-label')?.toLowerCase() || '';
                            return (t.includes('add') && t.includes('media')) || 
                                   (t.includes('upload') && t.includes('new')) ||
                                   (a.includes('add') && a.includes('media'));
                        });
                        
                        if (addBtn) {
                            addBtn.click();
                            return true;
                        }
                        
                        // Strategy 2: The big "+" card logic (often in media list)
                        const plusBtn = document.querySelector('.Polaris-DropZone, [class*="DropZone"], [class*="file-input"], [class*="FileUpload"]');
                        if (plusBtn) {
                             plusBtn.click();
                             return true;
                        }
                        
                        return false;
                    }''')
                    
                    if not clicked:
                        try:
                             # Try typical Shopify Add Media button specific class classes
                             # Generic "Add" might hit something else, so be specific if possible
                             # Or use locator with high tolerance
                             await page.locator('.Polaris-Button--text, button:has-text("Add")').first.click(timeout=3000)
                        except:
                             pass
                
                file_chooser = await fc_info.value
                await file_chooser.set_files(image_path)
                
                print("    -> Used FileChooser strategy (Success)")
                await asyncio.sleep(5) 
                return 
                
            except Exception as e:
                print(f"  [Attempt {attempt+1}] Upload failed: {e}")
                await asyncio.sleep(2)
        
        print(f"  ❌ Failed to upload image after {max_retries} attempts.")
"""

with open(target_file, 'r', encoding='utf-8') as f:
    content = f.read()

# Find the start of the method
marker = '    async def upload_single_image(self, page, image_path):'
start_idx = content.find(marker)

if start_idx != -1:
    # Keep content up to the marker
    new_content = content[:start_idx] + new_method
    
    with open(target_file, 'w', encoding='utf-8') as f:
        f.write(new_content)
    print("Successfully patched shopify_uploader.py")
else:
    print("Could not find method signature to replace")
