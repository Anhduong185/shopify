"""
Base Scraper for AliExpress and other e-commerce sites
"""

import asyncio
import re
import os
import aiohttp
import aiofiles
import random
from pathlib import Path
from typing import Dict, List, Optional
from core.browser import get_browser, get_pages
from core.human_like import human_scroll, random_pause



class BaseScraper:
    """
    Scraper cho các trang e-commerce (AliExpress, etc.)
    """
    
    def __init__(self, browser=None):
        self.browser = browser
        # Use APPDATA folder to avoid permission issues in Program Files
        appdata = os.environ.get('APPDATA', os.path.expanduser('~'))
        self.data_dir = Path(appdata) / 'ShopifyBatchTool' / 'data' / 'images'
        self.data_dir.mkdir(parents=True, exist_ok=True)
    
    async def _click_spec_view_more(self, page):
        """
        Click nút 'View more' cụ thể của phần Specifications.
        Tìm nút 'View more' nằm SAU tiêu đề 'Specifications'.
        """
        print("Looking for Specifications View More button...")
        try:
            clicked = await page.evaluate('''() => {
                // 1. Tìm header Specifications
                const headers = Array.from(document.querySelectorAll('h1, h2, h3, h4, h5, h6, div, span, b, strong'));
                let specHeader = null;
                
                for (const el of headers) {
                    const text = el.innerText?.trim()?.toLowerCase() || '';
                    if (text === 'specifications' || text === 'specification' || 
                        text === 'thông số' || text === 'thông số kỹ thuật' ||
                        text === 'chi tiết sản phẩm') {
                        // Kiểm tra xem có phải là element hiển thị rõ ràng không
                        const rect = el.getBoundingClientRect();
                        if (rect.width > 0 && rect.height > 0) {
                            specHeader = el;
                            break; // Lấy cái đầu tiên tìm thấy
                        }
                    }
                }
                
                if (!specHeader) {
                    console.log('Spec header not found');
                    return false;
                }
                
                console.log('Found Spec Header:', specHeader.innerText);
                
                // 2. Tìm nút View More nằm sau header này trong DOM
                const viewMoreTexts = ['view more', 'xem thêm', 'see more', 'show more'];
                const allButtons = Array.from(document.querySelectorAll('span, a, button, div'));
                
                let targetBtn = null;
                let minDistance = 100000;
                
                for (const btn of allButtons) {
                    const text = btn.innerText?.trim()?.toLowerCase();
                    if (viewMoreTexts.includes(text)) {
                        // Kiểm tra vị trí: Phải nằm sau specHeader trong DOM
                        // Compare Document Position: 4 có nghĩa là btn nằm sau specHeader
                        if (specHeader.compareDocumentPosition(btn) & Node.DOCUMENT_POSITION_FOLLOWING) {
                            
                            // Tính khoảng cách pixel dọc (Y axis) để đảm bảo nó gần đó chứ không phải footer
                            const headerRect = specHeader.getBoundingClientRect();
                            const btnRect = btn.getBoundingClientRect();
                            
                            // Chỉ lấy nút nằm bên dưới header
                            if (btnRect.top > headerRect.bottom) {
                                const distance = btnRect.top - headerRect.bottom;
                                if (distance < minDistance) {
                                    minDistance = distance;
                                    targetBtn = btn;
                                }
                            }
                        }
                    }
                }
                
                if (targetBtn) {
                    console.log('Clicking Spec View More:', targetBtn.innerText);
                    targetBtn.scrollIntoView({behavior: 'smooth', block: 'center'});
                    targetBtn.click();
                    return true;
                }
                
                console.log('No specific Spec View More button found');
                return false;
            }''')
            
            if clicked:
                print("  Clicked: Spec View More")
                await asyncio.sleep(0.3) # Wait for expansion (reduced)
            else:
                print("  No Spec View More button found (or already expanded)")
                
        except Exception as e:
            print(f"  Error clicking spec view more: {e}")
    
    async def init(self):
        self.browser = await get_browser()
    
    async def scrape_from_page(self, page) -> Dict:
        """
        Scrape product data từ một page ĐÃ MỞ SẴN (không cần goto).
        Dùng khi user đã mở sẵn trang AliExpress.
        """
        try:
            print(f"[Scraper] Reading from existing tab: {page.url[:50]}...")
            
            # Check for blocking
            is_blocked = await self._check_blocked(page)
            
            if is_blocked:
                print("⛔ BLOCKED: Page is showing block screen.")
                return {'title': None, 'error': 'BLOCKED'}
            
            # Fast scroll to trigger lazy load (Performance Optimization)
            # Thay vì human_scroll chậm, dùng JS scroll trực tiếp
            await page.evaluate("window.scrollTo(0, document.body.scrollHeight);")
            await asyncio.sleep(0.2) 
            await page.evaluate("window.scrollTo(0, 500);")
            await asyncio.sleep(0.2)
            
            # Wait for page to fully load product data
            print("Waiting for content to load...")
            try:
                await page.wait_for_selector(
                    'h1, [class*="title"], meta[property="og:title"]',
                    timeout=10000
                )
            except:
                pass
            
            await asyncio.sleep(0.2)
            
            # Click on Specification tab
            print("Clicking on Specification tab...")
            try:
                clicked = await page.evaluate('''() => {
                    const elements = document.querySelectorAll('span, a, div, li, button');
                    for (const el of elements) {
                        const text = el.innerText?.trim() || '';
                        if (text === 'Specifications' || text === 'Specification' || 
                            text === 'Thông số' || text === 'Thông số kỹ thuật') {
                            el.click();
                            return true;
                        }
                    }
                    return false;
                }''')
                if clicked:
                    print("  Clicked: Specifications tab")
                await asyncio.sleep(0.3)
            except Exception as e:
                print(f"  Could not click spec tab: {e}")
            
            # Scroll and click View More (SPECIFICALLY FOR SPECS)
            await page.evaluate("window.scrollBy(0, 500);")
            await asyncio.sleep(0.2)
            
            await self._click_spec_view_more(page)
            
            # Extract specs from DOM (reuse existing logic)
            dom_specs = await self._extract_dom_specs(page)
            
            if dom_specs and len(dom_specs) > 0:
                print(f"  Found {len(dom_specs)} specs from DOM")
                desc_html = "<h3>Specifications:</h3><ul>"
                for spec in dom_specs:
                    desc_html += f"<li><b>{spec['key']}:</b> {spec['val']}</li>"
                desc_html += "</ul>"
            else:
                desc_html = ""
            
            # Extract product data (title, images)
            product = await self._extract_product_data(page, page.url)
            
            if desc_html:
                product['description'] = desc_html
            
            # Try Python regex if no description
            if not product.get('description'):
                html_content = await page.content()
                specs = self._extract_specs_python(html_content)
                if specs:
                    product['description'] = specs
            
            print(f'Scraped Product: {product.get("title", "Unknown")}')
            return product
            
        except Exception as e:
            print(f"[Scraper] Error scraping from existing page: {e}")
            import traceback
            traceback.print_exc()
            return {'title': None, 'error': str(e)}
    
    async def _extract_dom_specs(self, page) -> list:
        """Extract specs from DOM - shared by scrape() and scrape_from_page()"""
        return await page.evaluate(r'''() => {
            const specs = [];
            const foundKeys = new Set();
            
            const isValidKey = (t) => {
                if (!t) return false;
                const clean = t.trim();
                if (clean.length < 2 || clean.length > 60) return false;
                const lower = clean.toLowerCase();
                if (lower.includes('delivery')) return false; 
                if (lower.includes('shipping')) return false;
                if (lower.includes('sold')) return false; 
                if (lower.includes('review')) return false;
                if (lower.includes('return')) return false;
                if (lower.includes('discount')) return false;
                if (lower.includes('off')) return false;
                if (lower.match(/^\d+(\.\d+)?$/)) return false; 
                if (clean.includes('$') || clean.includes('₫')) return false;
                return true;
            };

            const addSpec = (k, v) => {
                k = k?.trim();
                v = v?.trim();
                if (!k || !v) return;
                k = k.replace(/:$/, '').trim();
                if (isValidKey(k) && v.length > 0 && v.length < 300 && !foundKeys.has(k) && k !== v) {
                    specs.push({key: k, val: v});
                    foundKeys.add(k);
                }
            };

            // Strategy 0: div-based containers
            const specContainers = document.querySelectorAll('[class*="specification"], [class*="Specification"], [class*="product-prop"], [class*="ProductProps"]');
            specContainers.forEach(container => {
                const rows = container.querySelectorAll(':scope > div, :scope > tr');
                rows.forEach(row => {
                    const cells = row.querySelectorAll(':scope > div, :scope > td, :scope > span');
                    if (cells.length === 2) addSpec(cells[0].innerText, cells[1].innerText);
                    else if (cells.length === 4) {
                        addSpec(cells[0].innerText, cells[1].innerText);
                        addSpec(cells[2].innerText, cells[3].innerText);
                    }
                });
            });
            
            if (specs.length > 0) return specs;
            
            // Strategy 1: Tables
            document.querySelectorAll('table').forEach(table => {
                const txt = table.innerText.toLowerCase();
                if (txt.includes('delivery') || txt.includes('shipping')) return;
                table.querySelectorAll('tr').forEach(row => {
                    const cells = row.querySelectorAll('td, th');
                    if (cells.length === 2) addSpec(cells[0].innerText, cells[1].innerText);
                    if (cells.length === 4) {
                        addSpec(cells[0].innerText, cells[1].innerText);
                        addSpec(cells[2].innerText, cells[3].innerText);
                    }
                });
            });
            
            return specs;
        }''')
    
    async def scrape(self, url: str) -> Dict:
        """
        Scrape product data từ URL
        """
        if not self.browser:
            await self.init()
        
        # Get default context and create new page
        # ALWAYS use new_page() on browser to use default context (cookies)
        # Avoiding context.new_page() on default context which can raise errors
        page = await self.browser.new_page()
        
        try:
            print(f"Navigating to {url}...")
            await page.goto(url, wait_until='domcontentloaded', timeout=60000)
            
            # Check for blocking
            is_blocked = await self._check_blocked(page)
            
            if is_blocked:
                print("⛔ BLOCKED: Source website is blocking access.")
                print("👉 Please interact with the browser to solve the CAPTCHA or change Proxy.")
                print("   Waiting up to 5 minutes for you to navigate to the product page...")
                
                try:
                    await page.wait_for_function('''() => {
                        const t = document.title;
                        const b = document.body.innerText;
                        return !t.includes('Access to this page has been denied') &&
                               !t.includes('403 Forbidden') &&
                               !b.includes('Access to this page has been denied') &&
                               !t.includes('Just a moment...');
                    }''', timeout=300000, polling=2000)
                    
                    print("✅ Block cleared! Resuming scrape...")
                    await asyncio.sleep(3)
                except:
                    return {'title': None, 'error': 'BLOCKED_TIMEOUT'}
            
            # Human-like scroll để trigger lazy load
            await human_scroll(page, 'down', 500)
            await random_pause(1, 2)
            await human_scroll(page, 'down', 500)
            await random_pause(1, 2)
            
            # Wait for page to fully load product data
            print("Waiting for page to load...")
            try:
                # Wait for product title or image to appear
                await page.wait_for_selector(
                    'h1, [class*="title"], meta[property="og:title"]',
                    timeout=10000
                )
            except:
                pass  # Continue even if selector not found
            
            # Extra wait for dynamic content
            await asyncio.sleep(2)
            
            # Click on Specification tab to load specs (AliExpress 2024)
            print("Clicking on Specification tab...")
            try:
                # Click using JavaScript to find exact text match
                clicked = await page.evaluate('''() => {
                    // Find elements containing "Specifications" text
                    const elements = document.querySelectorAll('span, a, div, li, button');
                    for (const el of elements) {
                        const text = el.innerText?.trim() || '';
                        // Exact match for "Specifications" or contains it
                        if (text === 'Specifications' || text === 'Specification' || 
                            text === 'Thông số' || text === 'Thông số kỹ thuật') {
                            console.log('Clicking on:', text);
                            el.click();
                            return true;
                        }
                    }
                    return false;
                }''')
                
                if clicked:
                    print("  Clicked: Specifications tab")
                else:
                    print("  Could not find Specifications tab")
                    
                await asyncio.sleep(2)  # Wait for specs to load
                    
            except Exception as e:
                print(f"  Could not click spec tab: {e}")
            
            # Scroll down to make sure specs are in view
            await human_scroll(page, 'down', 500)
            await asyncio.sleep(1)
            
            # Click on "View More" / "Xem thêm" for SPECS only
            await self._click_spec_view_more(page)
            
            # Wait more and scroll to ensure specs are loaded
            await asyncio.sleep(0.5)
            try:
                await page.evaluate("window.scrollBy(0, 300);")
            except: pass
            await asyncio.sleep(0.2)
            
            # Extract specs directly from DOM table (AliExpress 2024)
            print("Extracting specs from DOM...")
            dom_specs = await page.evaluate(r'''() => {
                const specs = [];
                const foundKeys = new Set();
                
                // Helper: Is this a valid spec key?
                const isValidKey = (t) => {
                    if (!t) return false;
                    const clean = t.trim();
                    if (clean.length < 2 || clean.length > 60) return false;
                    const lower = clean.toLowerCase();
                    
                    // Critical filters (Recommendations/Shipping)
                    if (lower.includes('delivery')) return false; 
                    if (lower.includes('shipping')) return false;
                    if (lower.includes('sold')) return false; 
                    if (lower.includes('review')) return false;
                    if (lower.includes('return')) return false;
                    if (lower.includes('discount')) return false;
                    if (lower.includes('off')) return false;
                    
                    if (lower.match(/^\d+(\.\d+)?$/)) return false; 
                    if (clean.includes('$') || clean.includes('₫')) return false;
                    return true;
                };

                const addSpec = (k, v) => {
                    k = k?.trim();
                    v = v?.trim();
                    if (!k || !v) return;
                    
                    // Remove colons
                    k = k.replace(/:$/, '').trim();
                    
                    if (isValidKey(k) && v.length > 0 && v.length < 300 && !foundKeys.has(k) && k !== v) {
                        console.log('  [+] Accepted Spec:', k, '=', v.substring(0, 20) + '...');
                        specs.push({key: k, val: v});
                        foundKeys.add(k);
                    } else {
                        // console.log('  [-] Rejected:', k);
                    }
                };

                console.log('--- Starting DOM Extraction ---');
                
                // Strategy 0: AliExpress 2024 div-based rows (most common now)
                // Look for div rows with 2 or 4 cells (key-value pairs)
                const specContainers = document.querySelectorAll('[class*="specification"], [class*="Specification"], [class*="product-prop"], [class*="ProductProps"]');
                console.log('Found spec containers:', specContainers.length);
                
                specContainers.forEach(container => {
                    // Find rows (divs with multiple children that look like key-value)
                    const rows = container.querySelectorAll(':scope > div, :scope > tr');
                    rows.forEach(row => {
                        const cells = row.querySelectorAll(':scope > div, :scope > td, :scope > span');
                        if (cells.length === 2) {
                            addSpec(cells[0].innerText, cells[1].innerText);
                        } else if (cells.length === 4) {
                            addSpec(cells[0].innerText, cells[1].innerText);
                            addSpec(cells[2].innerText, cells[3].innerText);
                        }
                    });
                });
                
                if (specs.length > 0) {
                    console.log('Found specs via Strategy 0 (div containers)');
                    return specs;
                }
                
                // Strategy 0b: Look for any div with class containing "row" inside spec area
                const allDivRows = document.querySelectorAll('div[class*="row"], div[class*="Row"], div[class*="item"], div[class*="Item"]');
                allDivRows.forEach(row => {
                    const cells = row.querySelectorAll(':scope > div, :scope > span');
                    // Check if cells look like key-value (first is short, second is data)
                    if (cells.length >= 2) {
                        const key = cells[0].innerText?.trim();
                        const val = cells[1].innerText?.trim();
                        if (key && val && key.length < 50 && key.length > 1) {
                            addSpec(key, val);
                        }
                    }
                    if (cells.length >= 4) {
                        const key2 = cells[2].innerText?.trim();
                        const val2 = cells[3].innerText?.trim();
                        if (key2 && val2 && key2.length < 50 && key2.length > 1) {
                            addSpec(key2, val2);
                        }
                    }
                });
                
                if (specs.length > 0) {
                    console.log('Found specs via Strategy 0b (div rows)');
                    return specs;
                }

                // Strategy 1: Find Specification Header & adjacent content
                const headers = Array.from(document.querySelectorAll('div, h2, h3, span'));
                const specHeader = headers.find(el => {
                    const t = el.innerText?.trim()?.toLowerCase();
                    return t === 'specifications' || t === 'thông số' || t === 'chi tiết';
                });
                
                if (specHeader) {
                    console.log('Found Spec Header:', specHeader.innerText);
                    // Scroll to header to trigger lazy load if needed
                    specHeader.scrollIntoView({behavior: 'smooth', block: 'center'});
                    
                    // Look at siblings
                    let sibling = specHeader.nextElementSibling;
                    let attempt = 0;
                    while (sibling && attempt < 5) {
                         if (sibling.innerText && sibling.innerText.length > 5) {
                             // Check for TABLE inside sibling
                             const tables = sibling.tagName === 'TABLE' ? [sibling] : sibling.querySelectorAll('table');
                             if (tables.length > 0) {
                                 tables.forEach(table => {
                                     // Process table
                                     const rows = table.querySelectorAll('tr');
                                        rows.forEach(row => {
                                            const cells = row.querySelectorAll('td, th');
                                            if (cells.length === 2) addSpec(cells[0].innerText, cells[1].innerText);
                                            if (cells.length === 4) {
                                                addSpec(cells[0].innerText, cells[1].innerText);
                                                addSpec(cells[2].innerText, cells[3].innerText);
                                            }
                                        });
                                 });
                                 if (specs.length > 0) return specs;
                             }
                             
                             // Check for div-based rows inside sibling
                             const divRows = sibling.querySelectorAll(':scope > div');
                             divRows.forEach(row => {
                                 const cells = row.querySelectorAll(':scope > div, :scope > span');
                                 if (cells.length === 2) addSpec(cells[0].innerText, cells[1].innerText);
                                 if (cells.length === 4) {
                                     addSpec(cells[0].innerText, cells[1].innerText);
                                     addSpec(cells[2].innerText, cells[3].innerText);
                                 }
                             });
                             if (specs.length > 0) return specs;
                             
                             // Check for list items or rows inside
                             const items = sibling.querySelectorAll('li, .item, .row');
                             if (items.length > 0) {
                                 items.forEach(item => {
                                     // Check for colon
                                     if (item.innerText.includes(':')) {
                                         const parts = item.innerText.split(':');
                                         if (parts.length >= 2) addSpec(parts[0], parts.slice(1).join(':'));
                                     } 
                                     // Check for key/value children
                                     else {
                                         const k = item.querySelector('.title, .key, .label');
                                         const v = item.querySelector('.value, .content');
                                         if (k && v) addSpec(k.innerText, v.innerText);
                                     }
                                 });
                                 if (specs.length > 0) return specs;
                             }
                         }
                         sibling = sibling.nextElementSibling;
                         attempt++;
                    }
                }

                // Strategy 2: Tables (Standard)
                // Filter out tables that contain "Delivery" or "Shipping" in their text
                const tables = document.querySelectorAll('table');
                console.log('Examining', tables.length, 'tables');
                
                tables.forEach(table => {
                    const txt = table.innerText.toLowerCase();
                    if (txt.includes('delivery') || txt.includes('shipping') || txt.includes('total price')) {
                        console.log('  Skipping generic/delivery table');
                        return;
                    }
                    
                    // If table has specific spec keywords, it's a strong candidate
                    const isStrong = txt.includes('brand') || txt.includes('model') || txt.includes('origin');
                    
                    const rows = table.querySelectorAll('tr');
                    rows.forEach(row => {
                        const cells = row.querySelectorAll('td, th');
                        if (cells.length === 2) addSpec(cells[0].innerText, cells[1].innerText);
                        if (cells.length === 4) {
                            addSpec(cells[0].innerText, cells[1].innerText);
                            addSpec(cells[2].innerText, cells[3].innerText);
                        }
                    });
                });
                
                if (specs.length > 0) return specs;

                // Strategy 3: Loose Div/Li Search (Fallback)
                console.log('Strategies 1 & 2 failed. Trying loose search...');
                const candidates = document.querySelectorAll('li, .prop, .item');
                candidates.forEach(el => {
                     // Must have child elements to be a key-value pair usually
                     if (el.children.length >= 2) {
                         const k = el.children[0].innerText;
                         const v = el.children[1].innerText;
                         if (k && v && k.length < 50) addSpec(k, v);
                     }
                });

                console.log('Total Specs found:', specs.length);
                return specs;
            }''')
            
            # Build description from DOM specs
            if dom_specs and len(dom_specs) > 0:
                print(f"  Found {len(dom_specs)} specs from DOM")
                desc_html = "<h3>Specifications:</h3><ul>"
                for spec in dom_specs:
                    desc_html += f"<li><b>{spec['key']}:</b> {spec['val']}</li>"
                desc_html += "</ul>"
            else:
                desc_html = ""
            
            # Extract product data using JavaScript (title, images)
            product = await self._extract_product_data(page, url)
            
            # Use DOM specs if found (PRIORITY over Python regex)
            if desc_html:
                product['description'] = desc_html
                print(f"  [Debug] Using DOM specs as description")
            
            # If no DOM description, try Python regex on page content
            if not product.get('description'):
                print("[Debug] JavaScript found no specs, trying Python regex...")
                html_content = await page.content()
                specs = self._extract_specs_python(html_content)
                if specs:
                    product['description'] = specs
                    print(f"[Debug] Python regex found specs: {len(specs)} chars")
            
            # RETRY LOOP: If still no specs, keep trying
            retry_count = 0
            max_retries = 5
            while not product.get('description') and retry_count < max_retries:
                retry_count += 1
                print(f"[Retry {retry_count}/{max_retries}] Specs not found, scrolling and waiting...")
                
                # Scroll more and wait
                await human_scroll(page, 'down', 300)
                await asyncio.sleep(2)
                
                # Try click View More again (TARGETED)
                await self._click_spec_view_more(page)
                
                await asyncio.sleep(1)
                
                # Try DOM extraction again
                dom_specs = await page.evaluate(r'''() => {
                    const specs = [];
                    const foundKeys = new Set();
                    const addSpec = (k, v) => {
                        k = k?.trim();
                        v = v?.trim();
                        if (!k || !v || k.length < 2 || k.length > 60 || v.length > 300) return;
                        k = k.replace(/:$/, '').trim();
                        if (!foundKeys.has(k) && k !== v) {
                            specs.push({key: k, val: v});
                            foundKeys.add(k);
                        }
                    };
                    
                    // Try tables
                    document.querySelectorAll('table').forEach(table => {
                        const rows = table.querySelectorAll('tr');
                        rows.forEach(row => {
                            const cells = row.querySelectorAll('td, th');
                            if (cells.length === 2) addSpec(cells[0].innerText, cells[1].innerText);
                            if (cells.length === 4) {
                                addSpec(cells[0].innerText, cells[1].innerText);
                                addSpec(cells[2].innerText, cells[3].innerText);
                            }
                        });
                    });
                    
                    // Try div-based specs
                    const containers = document.querySelectorAll('[class*="specification"], [class*="Specification"], [class*="product-prop"]');
                    containers.forEach(c => {
                        const divRows = c.querySelectorAll(':scope > div');
                        divRows.forEach(row => {
                            const cells = row.querySelectorAll(':scope > div, :scope > span');
                            if (cells.length === 2) addSpec(cells[0].innerText, cells[1].innerText);
                        });
                    });
                    
                    return specs;
                }''')
                
                if dom_specs and len(dom_specs) > 0:
                    desc_html = "<h3>Specifications:</h3><ul>"
                    for spec in dom_specs:
                        desc_html += f"<li><b>{spec['key']}:</b> {spec['val']}</li>"
                    desc_html += "</ul>"
                    product['description'] = desc_html
                    print(f"  [Retry] Found {len(dom_specs)} specs!")
                else:
                    # Try Python regex again
                    html_content = await page.content()
                    specs = self._extract_specs_python(html_content)
                    if specs:
                        product['description'] = specs
                        print(f"  [Retry] Python regex found specs!")
            
            print(f'Scraped Product: {product.get("title", "Unknown")}')
            
            # Return product data AND page reference so caller can close later
            product['_scrape_page'] = page
            return product
            
        except Exception as e:
            await page.close()
            raise e
    
    def _extract_specs_python(self, html: str) -> str:
        """
        Extract specifications using Python regex (more reliable than JS)
        """
        specs = []
        found_keys = set()
        
        # Pattern 1: attrName/attrValue (most common)
        pattern1 = re.compile(r'"attrName"\s*:\s*"([^"]+)"\s*,\s*"attrValue"\s*:\s*"([^"]+)"')
        for match in pattern1.finditer(html):
            key, val = match.groups()
            if key and val and key not in found_keys:
                specs.append(f"<b>{key}:</b> {val}")
                found_keys.add(key)
        
        # Pattern 2: propertyKey/propertyValue (2024 format)
        pattern2 = re.compile(r'"propertyKey"\s*:\s*"([^"]+)"\s*,\s*"propertyValue"\s*:\s*"([^"]+)"')
        for match in pattern2.finditer(html):
            key, val = match.groups()
            if key and val and key not in found_keys:
                specs.append(f"<b>{key}:</b> {val}")
                found_keys.add(key)
        
        # Pattern 3: skuProps format
        pattern3 = re.compile(r'"skuPropertyName"\s*:\s*"([^"]+)"[^}]*?"propertyValueDisplayName"\s*:\s*"([^"]+)"')
        for match in pattern3.finditer(html):
            key, val = match.groups()
            if key and val and key not in found_keys:
                specs.append(f"<b>{key}:</b> {val}")
                found_keys.add(key)
        
        # Pattern 4: attrList format
        pattern4 = re.compile(r'"attrList"\s*:\s*\[.*?"name"\s*:\s*"([^"]+)".*?"value"\s*:\s*"([^"]+)"')
        for match in pattern4.finditer(html):
            key, val = match.groups()
            if key and val and key not in found_keys:
                specs.append(f"<b>{key}:</b> {val}")
                found_keys.add(key)
        
        # Pattern 5: productPropShow with attrName and attrValues array
        pattern5 = re.compile(r'"attrName"\s*:\s*"([^"]+)"[^}]*?"attrValues"\s*:\s*\[\s*"([^"]+)"')
        for match in pattern5.finditer(html):
            key, val = match.groups()
            if key and val and key not in found_keys:
                specs.append(f"<b>{key}:</b> {val}")
                found_keys.add(key)
        
        # Pattern 6: props format (name/value)
        pattern6 = re.compile(r'"name"\s*:\s*"([^"]{1,40})"\s*,\s*"value"\s*:\s*"([^"]{1,100})"')
        for match in pattern6.finditer(html):
            key, val = match.groups()
            # Filter out non-spec data
            if (key and val and key not in found_keys and 
                not key.lower().startswith('http') and 
                not val.lower().startswith('http') and
                len(key) > 2 and len(val) > 0):
                specs.append(f"<b>{key}:</b> {val}")
                found_keys.add(key)
        
        # Pattern 7: specificationName/specificationValue
        pattern7 = re.compile(r'"specificationName"\s*:\s*"([^"]+)"[^}]*?"specificationValue"\s*:\s*"([^"]+)"')
        for match in pattern7.finditer(html):
            key, val = match.groups()
            if key and val and key not in found_keys:
                specs.append(f"<b>{key}:</b> {val}")
                found_keys.add(key)
        
        print(f"[Debug] Python regex found {len(specs)} specs")
        
        if specs:
            return "<h3>Specifications:</h3><ul>" + "".join(f"<li>{s}</li>" for s in specs) + "</ul>"
        return ""
    
    async def _check_blocked(self, page) -> bool:
        """
        Check if page is blocked by anti-bot
        """
        return await page.evaluate('''() => {
            const t = document.title;
            const b = document.body ? document.body.innerText : '';
            return t.includes('Access to this page has been denied') ||
                   b.includes('Access to this page has been denied') ||
                   t.includes('403 Forbidden') ||
                   t.includes('Just a moment...') ||
                   b.includes('Verify you are human');
        }''')
    async def _extract_product_data(self, page, url: str) -> Dict:
        """
        Extract product data from page - simplified JS, heavy processing in Python
        """
        # Get raw HTML for Python processing
        html_content = await page.content()
        
        # Simple JavaScript extraction (no regex in JS)
        basic_data = await page.evaluate('''() => {
            // 1. Title
            let title = document.querySelector('meta[property="og:title"]')?.content;
            if (!title) title = document.title;
            if (title) title = title.split(' - AliExpress')[0].split(' | AliExpress')[0].trim();
            
            // 2. Get images from DOM only (no regex)
            let images = [];
            
            // Main product images
            const domImgs = document.querySelectorAll('.images-view-item img, .pdp-main-image img, .magnifier-image');
            domImgs.forEach(img => {
                let src = img.src;
                if (src && src.includes('/kf/') && 
                    !src.includes('50x50') && 
                    !src.includes('100x100') &&
                    !src.includes('/sku/')) {
                    images.push(src.split('_')[0]);
                }
            });
            
            // OG image as backup
            const ogImg = document.querySelector('meta[property="og:image"]')?.content;
            if (images.length === 0 && ogImg) images.push(ogImg);
            
            // Large images fallback
            if (images.length === 0) {
                const imgs = Array.from(document.querySelectorAll('img'));
                images = imgs.filter(img => img.width > 300 && img.height > 300).map(img => img.src);
            }
            
            images = [...new Set(images)];
            
            return {
                title: title,
                images: images
            };
        }''')
        
        # Now use Python regex on raw HTML for images and specs
        images = basic_data.get('images', [])
        
        # Python regex for images if JS didn't find any
        if len(images) < 3:
            images.extend(self._extract_images_python(html_content))
            images = list(dict.fromkeys(images))[:10]  # Dedupe, limit to 10
        
        # Python regex for specifications (fallback)
        description = self._extract_specs_python(html_content)
        
        # DEBUG: Save HTML for analysis if no specs found
        if not description:
            try:
                debug_path = self.data_dir / 'debug_page.html'
                with open(debug_path, 'w', encoding='utf-8') as f:
                    f.write(html_content)
                print(f"[Debug] Saved page HTML to {debug_path} for analysis")
            except:
                pass
        
        return {
            'title': basic_data.get('title'),
            'price': None,
            'description': description,
            'images': images
        }
    
    def _extract_images_python(self, html: str) -> list:
        """
        Extract images using Python regex
        """
        images = []
        
        # Pattern for AliExpress image URLs
        pattern = re.compile(r'https?://[^\s"\']+/kf/[^\s"\']+\.(?:jpg|jpeg|png)', re.IGNORECASE)
        matches = pattern.findall(html)
        
        for url in matches:
            # Filter out small/thumbnail images
            if ('50x50' not in url and '100x100' not in url and 
                '150x150' not in url and '/sku/' not in url and
                '48x48' not in url and '/prop/' not in url):
                # Clean URL - remove resize suffix
                clean_url = url.split('_')[0] if '_' in url else url
                if clean_url not in images:
                    images.append(clean_url)
        
        return images[:10]
    
    async def download_images(self, product: Dict, max_images: int = 3) -> Dict:
        """
        Download images to local folder
        """
        image_paths = []
        target_images = product.get('images', [])[:max_images]
        
        async with aiohttp.ClientSession() as session:
            for i, img_url in enumerate(target_images):
                # Clean URL for high res
                clean_match = re.match(r'(.+?\.(?:jpg|jpeg|png))', img_url, re.IGNORECASE)
                if clean_match:
                    img_url = clean_match.group(1)
                
                # Ensure schema
                if img_url.startswith('//'):
                    img_url = 'https:' + img_url
                
                filename = f"img_{int(asyncio.get_event_loop().time() * 1000)}_{i}.jpg"
                filepath = self.data_dir / filename
                
                try:
                    print(f"Downloading (High-Res): {img_url}")
                    async with session.get(img_url, timeout=aiohttp.ClientTimeout(total=30)) as response:
                        if response.status == 200:
                            async with aiofiles.open(filepath, 'wb') as f:
                                await f.write(await response.read())
                            image_paths.append(str(filepath))
                except Exception as e:
                    print(f"Failed to download {img_url}: {e}")
        
        product['local_images'] = image_paths
        return product

    async def download_single_image(self, img_url: str) -> Optional[str]:
        """
        Download a single image and return its local path
        """
        try:
            # Clean URL
            clean_match = re.match(r'(.+?\.(?:jpg|jpeg|png))', img_url, re.IGNORECASE)
            if clean_match:
                img_url = clean_match.group(1)
            
            if img_url.startswith('//'):
                img_url = 'https:' + img_url
            
            filename = f"img_{int(asyncio.get_event_loop().time() * 1000)}_{random.randint(100,999)}.jpg"
            filepath = self.data_dir / filename
            
            async with aiohttp.ClientSession() as session:
                print(f"Downloading stream: {img_url}")
                async with session.get(img_url, timeout=aiohttp.ClientTimeout(total=20)) as response:
                    if response.status == 200:
                        async with aiofiles.open(filepath, 'wb') as f:
                            await f.write(await response.read())
                        return str(filepath)
        except Exception as e:
            print(f"Failed to download single image {img_url}: {e}")
        return None
