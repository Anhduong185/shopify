"""
Shopify Product Uploader
Upload sản phẩm lên Shopify Admin với human-like behavior
"""

import asyncio
import random
from typing import Dict, Optional
from core.browser import get_browser, get_pages
from core.human_like import (
    human_type, human_click, human_move_mouse, 
    human_scroll, random_pause, longer_pause
)


class ShopifyUploader:
    """
    Upload products to Shopify Admin panel
    """
    
    def __init__(self, page=None):
        self.browser = None
        self.page = page
    
    async def init(self):
        self.browser = await get_browser()
    
    async def upload(self, product: Dict, tab_index: int = 0) -> bool:
        """
        Upload product to Shopify
        Tìm tab "Add Product" và điền thông tin
        """
        if not self.browser:
            await self.init()
        
        # 1. Find "Add product" tab
        pages = await get_pages()
        
        shopify_tabs = [
            p for p in pages 
            if '/products/new' in p.url or '/admin/products/create' in p.url
        ]
        
        if shopify_tabs:
            target_index = tab_index % len(shopify_tabs)
            page = shopify_tabs[target_index]
            print(f"Using Shopify Tab #{target_index + 1} (of {len(shopify_tabs)} found)")
        else:
            print("⚠️ Could not find any open 'Add Product' tab. Checking active tab...")
            page = pages[-1] if pages else None
        
        if not page:
            print("❌ No suitable tab found. Please open the 'Add Product' page in Shopify.")
            return False
        
        print(f"Using existing tab: {page.url}")
        
        try:
            await page.bring_to_front()
        except:
            pass
        
        # Check if blocked/login required
        if 'login' in page.url or 'accounts.shopify.com' in page.url:
            print("⚠️ Access blocked or not logged in.")
            return False
        
        if not product.get('title'):
            print("CRITICAL: No Product Title found.")
            return False
        
        print(f'Title to fill: "{product["title"]}"')
        print("Filling product details...")
        
        # Random pause before starting (like human thinking)
        await random_pause(2, 4)
        
        # --- 1. Fill Title ---
        await self._fill_title(page, product['title'])
        
        # --- 2. Fill Description ---
        if product.get('description'):
            await self._fill_description(page, product['description'])
        else:
            print("⚠️ No description/specifications found to fill.")
        
        # --- 3. Upload Images ---
        if product.get('local_images'):
            await self._upload_images(page, product['local_images'])
        
        print("⏸️ Skipping Auto-Save. Please review and save manually.")
        return True
    
    async def _fill_title(self, page, title: str):
        """
        Fill product title with human-like behavior
        """
        try:
            # Try standard input first
            title_input = await page.wait_for_selector(
                'input[name="title"], input[id*="TextField"]', 
                timeout=3000
            )
            
            if title_input:
                # Get bounding box for human-like click
                box = await title_input.bounding_box()
                if box:
                    # Move mouse to input field naturally
                    target_x = box['x'] + box['width'] / 2
                    target_y = box['y'] + box['height'] / 2
                    await human_move_mouse(page, target_x, target_y)
                
                await random_pause(0.3, 0.8)
                
                # Triple click to select all (if any existing text)
                await title_input.click(click_count=3)
                await random_pause(0.2, 0.5)
                
                # Human-like typing
                await human_type(page, 'input[name="title"], input[id*="TextField"]', title)
                print("Typed Title (Human-like).")
            else:
                print("⚠️ Could not focus Title input. Skipping Title.")
                
        except Exception as e:
            print(f"Title fill error: {e}")
    
    async def _fill_description(self, page, description: str):
        """
        Fill product description using system clipboard + Ctrl+V paste.
        This mimics manual copy-paste which works with ProseMirror.
        """
        import pyperclip
        
        try:
            print(f"[Debug] Description length: {len(description)} chars.")
            
            # Convert HTML to plain text
            plain_text = await page.evaluate('''(html) => {
                const temp = document.createElement('div');
                temp.innerHTML = html;
                return temp.innerText || temp.textContent || '';
            }''', description)
            
            print(f"[Debug] Plain text length: {len(plain_text)} chars.")
            
            # Wait for page to be ready (tab is already open)
            print("[Debug] Scrolling to Description area...")
            
            # Scroll UP first to ensure we're at the top where Description is
            await page.evaluate('window.scrollTo(0, 0)')
            await asyncio.sleep(0.5)
            
            # Scroll down a bit to Description area
            await page.evaluate('window.scrollTo(0, 200)')
            await asyncio.sleep(1)
            
            # Wait for any contenteditable to appear (with timeout)
            try:
                await page.wait_for_selector('[contenteditable="true"]', timeout=10000)
                print("[Debug] Found contenteditable element")
            except:
                print("[Debug] Timeout waiting for contenteditable - page may need more time")
            
            await asyncio.sleep(0.5)
            
            # Try to find and click the description editor
            clicked = False
            
            # Method 0: Click on "Description" text, then move mouse down and click into editor
            print("[Debug] Trying to click Description label and move down...")
            try:
                # Find the Description text
                desc_label = page.locator('text="Description"').first
                if await desc_label.count() > 0:
                    # Get bounding box of Description label
                    box = await desc_label.bounding_box()
                    if box:
                        # Calculate position: same X, but Y + ~100px (below the label into editor)
                        click_x = box['x'] + box['width'] / 2
                        click_y = box['y'] + box['height'] + 80  # 80px below label
                        
                        # Click at calculated position
                        await page.mouse.click(click_x, click_y)
                        await asyncio.sleep(0.3)
                        clicked = True
                        print(f"[Debug] Clicked at ({click_x}, {click_y}) below Description label")
            except Exception as e:
                print(f"[Debug] Description label click failed: {e}")
            
            # Method 1: Click using Playwright selector directly
            if not clicked:
                selectors_to_try = [
                    'div.ProseMirror[contenteditable="true"]',
                    '[data-block-editor-prose-mirror]',
                    '.Polaris-TextField__Input[contenteditable="true"]',
                    '[aria-label*="Description"]',
                    '[aria-label*="description"]',
                ]
                
                for selector in selectors_to_try:
                    try:
                        count = await page.locator(selector).count()
                        if count > 0:
                            await page.locator(selector).first.click(timeout=2000)
                            clicked = True
                            print(f"[Debug] Clicked editor with selector: {selector}")
                            break
                    except:
                        continue
            
            # Method 2: If still not clicked, use JavaScript
            if not clicked:
                clicked = await page.evaluate('''() => {
                    // Find Description label and click nearby editor
                    const labels = document.querySelectorAll('label, span, div');
                    for (const label of labels) {
                        const text = label.innerText?.trim() || '';
                        if (text === 'Description' || text === 'Mô tả') {
                            // Look for editor in parent or siblings
                            let parent = label.parentElement;
                            for (let i = 0; i < 5 && parent; i++) {
                                const editor = parent.querySelector('[contenteditable="true"]');
                                if (editor) {
                                    editor.click();
                                    editor.focus();
                                    return true;
                                }
                                parent = parent.parentElement;
                            }
                        }
                    }
                    
                    // Fallback: find all contenteditable, skip first (title)
                    const editables = document.querySelectorAll('[contenteditable="true"]');
                    console.log('Found editables:', editables.length);
                    if (editables.length >= 2) {
                        editables[1].click();
                        editables[1].focus();
                        return true;
                    }
                    
                    return false;
                }''')
            
            if not clicked:
                print("⚠️ Could not click on description editor, trying direct Playwright click...")
                # Last resort: try clicking any contenteditable
                try:
                    await page.locator('[contenteditable="true"]').nth(1).click(timeout=3000)
                    clicked = True
                except:
                    try:
                        await page.locator('[contenteditable="true"]').first.click(timeout=3000)
                        clicked = True
                    except:
                        pass
            
            if not clicked:
                print("⚠️ All click methods failed, using fallback")
                await self._fill_description_fallback(page, description)
                return
            
            await random_pause(0.5, 0.8)
            
            # Select all existing content
            await page.keyboard.press('Control+a')
            await random_pause(0.2, 0.3)
            
            # Copy plain text to SYSTEM clipboard using pyperclip
            pyperclip.copy(plain_text)
            print("[Debug] Copied to system clipboard via pyperclip")
            
            # Wait a bit for clipboard to be ready
            await asyncio.sleep(0.3)
            
            # Paste using Ctrl+V - this uses the REAL system clipboard
            await page.keyboard.press('Control+v')
            print("[Debug] Pressed Ctrl+V")
            
            await random_pause(0.8, 1.2)
            
            # Click title to blur and confirm changes
            try:
                await page.click('input[name="title"]')
                await random_pause(0.3, 0.5)
            except:
                pass
            
            print("✅ Description filled (System clipboard + Ctrl+V).")
                
        except Exception as e:
            print(f"Description fill failed: {e}")
            import traceback
            traceback.print_exc()
            await self._fill_description_fallback(page, description)
    
    async def _fill_description_fallback(self, page, description: str):
        """
        Fallback method for filling description using pyperclip + Ctrl+V
        This is the ONLY reliable way to make ProseMirror save the content
        """
        import pyperclip
        
        try:
            print("[Debug] Fallback: Using pyperclip + Ctrl+V method")
            
            # Convert HTML to plain text
            plain_text = await page.evaluate('''(html) => {
                const temp = document.createElement('div');
                temp.innerHTML = html;
                return temp.innerText || temp.textContent || '';
            }''', description)
            
            # Scroll to make description visible
            await page.evaluate('window.scrollTo(0, 300)')
            await asyncio.sleep(0.5)
            
            # Find and click on any contenteditable (description editor)
            # Try clicking by executing JS to find and focus the editor
            clicked = await page.evaluate('''() => {
                const editables = document.querySelectorAll('[contenteditable="true"]');
                console.log('Fallback: Found editables:', editables.length);
                
                // Skip first one (usually title), click second
                if (editables.length >= 2) {
                    editables[1].focus();
                    editables[1].click();
                    return true;
                } else if (editables.length >= 1) {
                    editables[0].focus();
                    editables[0].click();
                    return true;
                }
                return false;
            }''')
            
            if not clicked:
                print("⚠️ Fallback: Could not find any contenteditable")
                return
            
            await asyncio.sleep(0.5)
            
            # Select all existing content
            await page.keyboard.press('Control+a')
            await asyncio.sleep(0.3)
            
            # Copy plain text to REAL system clipboard using pyperclip
            pyperclip.copy(plain_text)
            print(f"[Debug] Copied {len(plain_text)} chars to system clipboard")
            
            # Wait for clipboard
            await asyncio.sleep(0.3)
            
            # Paste using Ctrl+V - this uses REAL system clipboard
            await page.keyboard.press('Control+v')
            print("[Debug] Pressed Ctrl+V to paste")
            
            await asyncio.sleep(1)
            
            # Click title to blur and trigger save
            try:
                await page.click('input[name="title"]')
                await asyncio.sleep(0.3)
            except:
                pass
            
            print("✅ Description filled (Fallback: pyperclip + Ctrl+V).")
            return
            
            # Strategy 2: Click on editor area and use keyboard to paste
            print("[Debug] Trying click + type strategy...")
            
            # Find and click the description area
            desc_editor = await page.query_selector('.ProseMirror[contenteditable="true"]')
            if not desc_editor:
                desc_editor = await page.query_selector('[contenteditable="true"]:not([aria-label*="search"])')
            
            if desc_editor:
                await desc_editor.click()
                await random_pause(0.3, 0.6)
                
                # Select all and replace
                await page.keyboard.press('Control+a')
                await random_pause(0.1, 0.3)
                
                # Type the content (HTML will be rendered as text, but at least it fills)
                # For HTML, we need to use clipboard
                await page.evaluate('''(text) => {
                    // Copy HTML to clipboard
                    const type = 'text/html';
                    const blob = new Blob([text], { type });
                    const data = [new ClipboardItem({ [type]: blob })];
                    navigator.clipboard.write(data);
                }''', description)
                
                # Paste
                await page.keyboard.press('Control+v')
                await random_pause(0.3, 0.5)
                
                print("✅ Description filled (Clipboard paste).")
                return
            
            # Strategy 3: Find any contenteditable and fill using execCommand (More robust)
            print("[Debug] Trying generic contenteditable strategy...")
            
            # IMPORTANT: Wait for page to fully load before trying to find editor
            await asyncio.sleep(2)
            
            filled_generic = await page.evaluate('''(html) => {
                const editables = Array.from(document.querySelectorAll('[contenteditable="true"], [role="textbox"], iframe'));
                
                for (const el of editables) {
                    // IFRAME handling (TinyMCE)
                    if (el.tagName === 'IFRAME') {
                        try {
                            const doc = el.contentDocument || el.contentWindow.document;
                            const body = doc.body;
                            if (body.getAttribute('contenteditable') === 'true' || body.id === 'tinymce') {
                                body.innerHTML = html;
                                return true;
                            }
                        } catch (e) { console.log(e); }
                        continue;
                    }

                    const label = el.getAttribute('aria-label') || '';
                    const placeholder = el.getAttribute('placeholder') || '';
                    const id = el.id || '';
                    
                    // Skip search/title
                    if ((label + placeholder + id).toLowerCase().includes('search')) continue;
                    if (label.toLowerCase().includes('title')) continue;
                    
                    // Try to focus and insert using execCommand
                    try {
                        el.focus();
                        
                        // Select all first
                        document.execCommand('selectAll', false, null);
                        
                        // Use execCommand for undo history and proper event triggering
                        const success = document.execCommand('insertHTML', false, html);
                        if (success) {
                            // Trigger events
                            el.dispatchEvent(new Event('input', { bubbles: true }));
                            el.dispatchEvent(new Event('change', { bubbles: true }));
                            return 'execCommand';
                        }
                        
                        // Fallback to innerHTML
                        el.innerHTML = html;
                        el.dispatchEvent(new Event('input', { bubbles: true }));
                        el.dispatchEvent(new Event('change', { bubbles: true }));
                        return 'innerHTML';
                    } catch (e) {
                         console.log(e);
                    }
                }
                return false;
            }''', description)
            
            if filled_generic:
                print(f"✅ Description filled (Generic strategy: {filled_generic}).")
                
                # CRITICAL: Type something then delete to force ProseMirror to recognize content
                await random_pause(0.3, 0.5)
                await page.keyboard.press('End')
                await page.keyboard.type(' X')
                await random_pause(0.2, 0.3)
                await page.keyboard.press('Backspace')
                await page.keyboard.press('Backspace')
                await random_pause(0.3, 0.5)
                
                # Click title to blur and force save
                try:
                    await page.click('input[name="title"]')
                    await random_pause(0.3, 0.5)
                except:
                    pass
            else:
                print("⚠️ Failed to fill description with all strategies.")
                # Last resort: Try clicking center of screen? No, risky.
            
        except Exception as e:
            print(f"Description fill error: {e}")
    
    async def _upload_images(self, page, image_paths: list):
        """
        Upload images sequentially with human-like delays
        """
        try:
            print(f"Uploading {len(image_paths)} images sequentially...")
            
            for i, image_path in enumerate(image_paths):
                print(f"Processing image {i + 1}/{len(image_paths)}...")
                
                try:
                    # Find file input
                    file_input = await page.query_selector('input[type="file"]')
                    
                    if file_input:
                        await file_input.set_input_files(image_path)
                        
                        # Wait for upload with random delay
                        # User requested slow upload for images even in FAST MODE
                        await asyncio.sleep(3)
                    else:
                        # Fallback: Try file chooser
                        async with page.expect_file_chooser(timeout=2000) as fc_info:
                            await page.evaluate('''() => {
                                const btns = Array.from(document.querySelectorAll('button'));
                                const addBtn = btns.find(b => b.innerText.includes('Add') || b.innerText.includes('Upload'));
                                if (addBtn) addBtn.click();
                            }''')
                        
                        file_chooser = await fc_info.value
                        await file_chooser.set_files(image_path)
                    
                except Exception as e:
                    print(f"  -> Failed to upload image {i + 1}: {e}")
                
                # Sequential delay with randomness - FORCE SLOW
                print("  Waiting for upload to process...")
                await asyncio.sleep(5)
            
            print("✅ All images uploaded.")
            
        except Exception as e:
            print(f"Image upload error: {e}")

    # --- Public Methods for Interleaved Workflow ---
    
    async def reset_to_new_product(self, page):
        """Navigate to Add Product page"""
        if "/products/new" not in page.url:
            await page.goto("https://admin.shopify.com/store/iqgp90-rj/products/new", wait_until='domcontentloaded')
        
        # Wait for Title input
        try:
            await page.wait_for_selector('input[name="title"], input[id*="TextField"]', timeout=30000)
        except:
             print("⚠️ Timeout waiting for Add Product page load")

    async def fill_title(self, page, title):
        await self._fill_title(page, title)

    async def fill_description(self, page, desc):
        await self._fill_description(page, desc)

    async def upload_single_image(self, page, image_path):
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
