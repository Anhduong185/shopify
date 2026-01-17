"""
Human-like behavior simulation
Để bypass automation detection
"""

import asyncio
import random
import math
from typing import Tuple, List

# Configuration
FAST_MODE = True  # Enable for 10x speed speedup

def bezier_curve(t: float, p0: float, p1: float, p2: float, p3: float) -> float:
    """
    Cubic Bezier curve calculation
    """
    return (1-t)**3 * p0 + 3*(1-t)**2 * t * p1 + 3*(1-t) * t**2 * p2 + t**3 * p3


def generate_bezier_path(
    start: Tuple[float, float], 
    end: Tuple[float, float], 
    steps: int = 20
) -> List[Tuple[float, float]]:
    """
    Tạo đường di chuyển chuột theo Bezier curve (như người thật)
    """
    x0, y0 = start
    x3, y3 = end
    
    # Random control points để tạo đường cong tự nhiên
    dx = x3 - x0
    dy = y3 - y0
    distance = math.sqrt(dx**2 + dy**2)
    offset = distance * random.uniform(0.2, 0.5)
    
    x1 = x0 + dx * random.uniform(0.2, 0.4) + random.uniform(-offset, offset)
    y1 = y0 + dy * random.uniform(0.2, 0.4) + random.uniform(-offset, offset)
    
    x2 = x0 + dx * random.uniform(0.6, 0.8) + random.uniform(-offset, offset)
    y2 = y0 + dy * random.uniform(0.6, 0.8) + random.uniform(-offset, offset)
    
    path = []
    for i in range(steps + 1):
        t = i / steps
        jitter_x = random.uniform(-2, 2)
        jitter_y = random.uniform(-2, 2)
        
        x = bezier_curve(t, x0, x1, x2, x3) + jitter_x
        y = bezier_curve(t, y0, y1, y2, y3) + jitter_y
        path.append((x, y))
        
    return path


async def human_move_mouse(page, selector: str = None, x: int = None, y: int = None):
    """
    Di chuyển chuột tới element hoặc toạ độ theo đường cong tự nhiên
    """
    if selector:
        try:
            element = await page.wait_for_selector(selector, timeout=5000)
            if not element:
                return
            box = await element.bounding_box()
            if not box:
                return
            target_x = box['x'] + box['width'] * random.uniform(0.2, 0.8)
            target_y = box['y'] + box['height'] * random.uniform(0.2, 0.8)
        except:
            return
    else:
        target_x, target_y = x, y

    # FAST MODE SKIP
    if FAST_MODE:
        try:
            await page.mouse.move(target_x, target_y)
        except:
            pass
        return

    # Lấy vị trí hiện tại (giả lập, vì playwright ko support get mouse pos trực tiếp dễ dàng)
    # Ta giả định bắt đầu từ random vị trí nào đó hoặc 0,0 nếu chưa track
    start_x = random.randint(0, 100) 
    start_y = random.randint(0, 100)
    
    steps = random.randint(15, 25)
    path = generate_bezier_path((start_x, start_y), (target_x, target_y), steps)
    
    for point in path:
        await page.mouse.move(point[0], point[1])
        await asyncio.sleep(random.uniform(0.001, 0.003))


async def human_type(page, selector: str, text: str, delay_min=0.03, delay_max=0.07):
    """
    Type text into a selector with random delays between keystrokes to simulate human typing.
    """
    # FAST MODE
    if FAST_MODE:
        try:
            # User requested "Copy Paste" behavior (instant fill with event trigger)
            await page.focus(selector)
            await page.evaluate('(text) => document.execCommand("insertText", false, text)', text)
        except Exception:
            # Fallback to fast typing if execCommand fails
            await page.type(selector, text, delay=5)
        return

    element = await page.wait_for_selector(selector)
    if not element:
        print(f"Selector {selector} not found for typing.")
        return

    await element.focus()
    
    for char in text:
        await page.keyboard.type(char)
        
        # Random delay between keystrokes
        if char == ' ':
            delay = random.uniform(delay_max, delay_max * 2)
        else:
            delay = random.uniform(delay_min, delay_max)
        await asyncio.sleep(delay)
    
    await asyncio.sleep(random.uniform(0.3, 0.7))


async def human_scroll(page, direction: str = 'down', amount: int = 300):
    """
    Scroll với behavior như người thật
    """
    # FAST MODE
    if FAST_MODE:
        if direction == 'down':
            await page.mouse.wheel(0, amount)
        else:
            await page.mouse.wheel(0, -amount)
        await asyncio.sleep(0.1)
        return

    if direction == 'down':
        delta = amount
    else:
        delta = -amount
    
    chunks = random.randint(3, 6)
    chunk_size = delta / chunks
    
    for _ in range(chunks):
        await page.mouse.wheel(0, chunk_size)
        await asyncio.sleep(random.uniform(0.05, 0.15))
    
    await asyncio.sleep(random.uniform(0.5, 1.5))


async def random_pause(min_seconds: float = 1.0, max_seconds: float = 3.0):
    """
    Random pause between actions (human thinking time)
    """
    if FAST_MODE:
        # Ultra fast pause
        pause = random.uniform(0.1, 0.3)
    else:
        pause = random.uniform(min_seconds, max_seconds)
    await asyncio.sleep(pause)


async def longer_pause():
    """
    Longer pause for major actions (3-8 seconds)
    """
    if FAST_MODE:
        # Fast mode: just 1 sec
        await asyncio.sleep(1)
    else:
        await asyncio.sleep(random.uniform(3, 8))


async def human_click(page, selector: str):
    """
    Simulate human click with random delay
    """
    if FAST_MODE:
        try:
            await page.click(selector)
        except:
             # Fallback if simple click fails (e.g. need wait)
             ele = await page.wait_for_selector(selector, timeout=2000)
             if ele: await ele.click()
        return

    # User-like behavior
    await human_move(page, selector)
    await random_pause(0.1, 0.3)
    await page.click(selector)
