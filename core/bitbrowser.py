"""
BitBrowser API Integration
Kết nối và điều khiển BitBrowser profiles
"""

import requests
from typing import Optional

BITBROWSER_API_URL = 'http://127.0.0.1:54345'


async def open_profile(profile_id: str) -> str:
    """
    Mở BitBrowser profile và trả về WebSocket/CDP endpoint
    """
    print(f"Opening BitBrowser Profile ID: {profile_id}...")
    
    try:
        response = requests.post(
            f"{BITBROWSER_API_URL}/browser/open",
            json={"id": profile_id},
            timeout=30
        )
        data = response.json()
        
        if data.get('success'):
            print('BitBrowser opened successfully.')
            ws_endpoint = data.get('data', {}).get('ws')
            
            if not ws_endpoint:
                raise Exception('Could not retrieve WebSocket Endpoint from BitBrowser response.')
            
            return ws_endpoint
        else:
            raise Exception(f"Failed to open BitBrowser profile: {data.get('msg')}")
            
    except requests.exceptions.RequestException as e:
        print(f'Error connecting to BitBrowser: {e}')
        print('Make sure BitBrowser is running and the API port is 54345.')
        raise


async def close_profile(profile_id: str) -> None:
    """
    Đóng BitBrowser profile
    """
    try:
        requests.post(
            f"{BITBROWSER_API_URL}/browser/close",
            json={"id": profile_id},
            timeout=10
        )
        print(f"Closed BitBrowser Profile {profile_id}")
    except requests.exceptions.RequestException as e:
        print(f'Error closing BitBrowser: {e}')


async def find_profile_by_name(name: str) -> Optional[str]:
    """
    Tìm profile ID theo tên
    """
    try:
        response = requests.post(
            f"{BITBROWSER_API_URL}/browser/list",
            json={"page": 0, "pageSize": 100},
            timeout=10
        )
        data = response.json()
        
        if data.get('success') and data.get('data', {}).get('list'):
            for profile in data['data']['list']:
                if profile.get('name') == name:
                    return profile.get('id')
        return None
        
    except requests.exceptions.RequestException as e:
        print(f'Error listing BitBrowser profiles: {e}')
        return None


async def get_active_profile_id() -> Optional[str]:
    """
    Tìm profile đang active (đang chạy)
    """
    try:
        response = requests.post(
            f"{BITBROWSER_API_URL}/browser/list",
            json={"page": 0, "pageSize": 100},
            timeout=10
        )
        data = response.json()
        
        if data.get('success') and data.get('data', {}).get('list'):
            for profile in data['data']['list']:
                # Check possible "active" indicators
                status = profile.get('status')
                pid = profile.get('pid', 0)
                
                if status in [1, '1'] or (pid and pid > 0):
                    name = profile.get('name', profile.get('id'))
                    print(f"Detected active profile: {name}")
                    return profile.get('id')
        
        return None
        
    except requests.exceptions.RequestException as e:
        print(f'Error checking active profiles: {e}')
        return None
