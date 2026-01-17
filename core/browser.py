"""
Browser Manager using Playwright
Kết nối và quản lý browser thông qua CDP
"""

from playwright.async_api import async_playwright, Browser, BrowserContext
from typing import Optional, List
import aiohttp


class BrowserManager:
    """
    Singleton browser manager for Playwright
    """
    _instance = None
    _playwright = None
    _browser: Optional[Browser] = None
    _context: Optional[BrowserContext] = None
    _ws_endpoint: Optional[str] = None
    _all_browsers: List[Browser] = []
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    async def connect(self, ws_endpoint: str = None) -> Browser:
        """
        Connect to browser via CDP (Chrome DevTools Protocol)
        """
        if ws_endpoint:
            self._ws_endpoint = ws_endpoint
        
        if self._browser and self._browser.is_connected():
            return self._browser
        
        if not self._playwright:
            self._playwright = await async_playwright().start()
        
        if self._ws_endpoint:
            print(f"Connecting to browser at {self._ws_endpoint}...")
            
            # Extract CDP URL from BitBrowser WebSocket endpoint
            # BitBrowser returns: ws://127.0.0.1:PORT/devtools/browser/UUID
            # Playwright needs: http://127.0.0.1:PORT
            cdp_url = self._ws_endpoint.replace('ws://', 'http://').split('/devtools')[0]
            
            try:
                self._browser = await self._playwright.chromium.connect_over_cdp(cdp_url)
                print("✅ Connected to browser via CDP")
            except Exception as e:
                print(f"❌ Failed to connect via CDP: {e}")
                print("Trying direct WebSocket connection...")
                # Fallback: try direct WS connection
                self._browser = await self._playwright.chromium.connect(self._ws_endpoint)
        else:
            # DISABLE Fallback launch to prevent opening vanilla Chrome
            # print("Launching new browser instance...")
            # self._browser = await self._playwright.chromium.launch(...)
            raise Exception("WebSocket Endpoint required to connect to BitBrowser. Launching vanilla Chrome is disabled.")
        
        return self._browser
    
    async def connect_to_any_browser(self) -> List[Browser]:
        """
        Try to connect to ANY browser with debugging enabled.
        Scans common ports: 9222, 9223, 9224, etc.
        Returns list of all connected browsers.
        """
        if not self._playwright:
            self._playwright = await async_playwright().start()
        
        self._all_browsers = []
        
        # Common debugging ports
        ports_to_try = [9222, 9223, 9224, 9225, 9226, 9227, 9228, 9229, 9230]
        
        for port in ports_to_try:
            cdp_url = f"http://127.0.0.1:{port}"
            try:
                # Check if port is actually open
                async with aiohttp.ClientSession() as session:
                    async with session.get(f"{cdp_url}/json/version", timeout=aiohttp.ClientTimeout(total=1)) as resp:
                        if resp.status != 200:
                            continue
                
                # Connect via CDP
                browser = await self._playwright.chromium.connect_over_cdp(cdp_url)
                self._all_browsers.append(browser)
                print(f"✅ Connected to browser on port {port}")
            except:
                pass  # Port not available or not a Chrome debug port
        
        return self._all_browsers
    
    async def get_browser(self) -> Browser:
        """
        Get current browser instance
        """
        if not self._browser or not self._browser.is_connected():
            raise Exception("Browser not connected. Call connect() first.")
        return self._browser
    
    async def get_all_browsers(self) -> List[Browser]:
        """
        Get all connected browsers
        """
        return self._all_browsers
    
    async def get_pages(self):
        """
        Get all open pages/tabs from all contexts
        """
        if not self._browser:
            raise Exception("Browser not connected")
        
        all_pages = []
        for context in self._browser.contexts:
            all_pages.extend(context.pages)
        
        return all_pages
    
    async def get_all_pages(self) -> list:
        """
        Get all pages from ALL connected browsers
        """
        all_pages = []
        
        # From main browser (BitBrowser)
        if self._browser and self._browser.is_connected():
            for context in self._browser.contexts:
                all_pages.extend(context.pages)
        
        # From all other browsers
        for browser in self._all_browsers:
            if browser.is_connected():
                for context in browser.contexts:
                    all_pages.extend(context.pages)
        
        return all_pages
    
    async def disconnect(self):
        """
        Disconnect from browser (keep browser open for manual interaction)
        """
        if self._browser:
            print("🔌 Disconnecting from browser...")
            # Note: disconnect() keeps browser running, close() would kill it
            try:
                await self._browser.close()
            except:
                pass
            self._browser = None
    
    async def close(self):
        """
        Close browser and cleanup
        """
        if self._browser:
            await self._browser.close()
            self._browser = None
        
        if self._playwright:
            await self._playwright.stop()
            self._playwright = None


# Singleton instance
_browser_manager = BrowserManager()


async def get_browser(ws_endpoint: str = None) -> Browser:
    """
    Get or create browser connection
    """
    return await _browser_manager.connect(ws_endpoint)


async def connect_to_any_browser() -> List[Browser]:
    """
    Try to connect to any browser with debugging enabled
    """
    return await _browser_manager.connect_to_any_browser()


async def get_all_pages() -> list:
    """
    Get all pages from all connected browsers
    """
    return await _browser_manager.get_all_pages()


async def get_pages():
    """
    Get all open pages
    """
    return await _browser_manager.get_pages()


async def disconnect_browser():
    """
    Disconnect from browser
    """
    await _browser_manager.disconnect()


async def close_browser():
    """
    Close browser completely
    """
    await _browser_manager.close()
