#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PolyU Blackboard Course Material Downloader (Improved Version)

Improvements over original main.py:
- Automatic cookie selection with CLI support
- Better error handling with specific exception types
- Progress tracking and status display
- Configuration separated from logic
- Duplicate file detection improvement
- Command-line argument support
- Structure-based mirroring (no more keyword categorization)
"""

import os
import re
import sys
import json
import argparse
import requests
import getCookie
from dotenv import load_dotenv
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
from typing import List, Tuple, Set, Optional

load_dotenv()

# ==================== CONFIGURATION ====================
BASE_URL = "https://learn.polyu.edu.hk"
OUTPUT_DIR = "PolyU_Course_Materials"
CACHE_FILE = "cache.json"

# URL patterns for identifying file types
FILE_URL_PATTERN = "bbcswebdav"
FOLDER_URL_PATTERN = "listContent.jsp"

# File extension detection
EXTENSION_MAP = {
    ".docx": ".docx",
    ".pptx": ".pptx",
    ".zip": ".zip",
    ".xlsx": ".xlsx",
    ".jpg": ".jpg",
    ".png": ".png",
    ".mp4": ".mp4",
}
DEFAULT_EXTENSION = ".pdf"

# ==================== COOKIE MANAGEMENT ====================

def list_available_courses() -> List[str]:
    """列出所有可用的課程 (優先從 cache.json 讀取)"""
    courses = set()
    
    # 1. 嘗試從 cache.json 讀取課程列表
    if os.path.exists(CACHE_FILE):
        try:
            with open(CACHE_FILE, 'r', encoding='utf-8') as f:
                data = json.load(f)
                if isinstance(data, dict):
                    courses.update(data.keys())
        except Exception as e:
            print(f"⚠️ 讀取 {CACHE_FILE} 失敗: {e}")
            
    # 2. Fallback: 從 .env 讀取 (相容舊版或 cache 未建立的情況)
    env_courses = {k.replace('_COOKIE', '') for k, v in os.environ.items() if k.endswith('_COOKIE') and k != 'COOKIE'}
    courses.update(env_courses)

    if not courses:
        return []
    
    return sorted(list(courses))


def get_cookie_for_course(course_code: str) -> Optional[str]:
    """根據課程代碼獲取 Cookie"""
    cookie_key = f"{course_code.upper()}_COOKIE"
    cookie = os.getenv(cookie_key)
    if not cookie:
        print(f"❌ 找不到課程 '{course_code}' 的 Cookie (環境變數: {cookie_key})")
        print("💡 請先執行 'python getCookie.py' 獲取課程 Cookie")
    return cookie


def get_course_folders(course_code: str) -> List[Tuple[str, str]]:
    """
    獲取課程的所有資料夾 URLs
    
    Args:
        course_code: 課程代碼 (例如: AMA1110)
        
    Returns:
        [(title, url), ...] 格式的列表
    """
    # 嘗試從 cache.json 讀取
    if os.path.exists(CACHE_FILE):
        try:
            with open(CACHE_FILE, 'r', encoding='utf-8') as f:
                data = json.load(f)
                
            course_data = data.get(course_code.upper()) or data.get(course_code)
            if course_data and "urls" in course_data:
                return [(item["content"], item["url"]) for item in course_data["urls"]]
        except Exception as e:
            print(f"⚠️ 讀取 {CACHE_FILE} 失敗: {e}")

    # Fallback: 嘗試從 .env 讀取 (舊版相容)
    urls_key = f"{course_code.upper()}_URLS"
    urls_string = os.getenv(urls_key)
    
    if not urls_string:
        return []

    # 解析格式: Title::URL|Title::URL
    folders = []
    for item in urls_string.split("|"):
        if "::" in item:
            title, url = item.split("::", 1)
            folders.append((title.strip(), url.strip()))
            
    return folders


def select_folder_interactive(course_code: str) -> Optional[str]:
    """互動式選擇課程資料夾"""
    folders = get_course_folders(course_code)

    if not folders:
        print(f"❌ 找不到課程 '{course_code}' 的資料夾")
        print("💡 請執行 'python getCookie.py' 重新獲取課程資訊")
        return None

    print(f"\n📁 課程 {course_code} 的資料夾列表:")
    for i, (title, _) in enumerate(folders, 1):
        print(f"  {i}. {title}")

    print(f"  0. 下載所有資料夾")

    try:
        choice = int(input("\n請選擇資料夾編號 (或按 Ctrl+C 取消): ").strip())

        if choice == 0:
            return "ALL"
        elif 1 <= choice <= len(folders):
            return folders[choice - 1][1]  # 返回 URL
        else:
            print("❌ 無效的選擇")
            return None
    except (ValueError, KeyboardInterrupt):
        print("\n❌ 已取消")
        return None


def select_course_interactive() -> Tuple[Optional[str], Optional[str]]:
    """互動式選擇課程並返回對應 (course_code, cookie)"""
    courses = list_available_courses()

    if not courses:
        print("❌ 未找到任何課程 Cookie")
        print("💡 請先執行 'python getCookie.py' 獲取課程 Cookie")
        return None, None

    print("\n📚 可用課程列表:")
    for i, course in enumerate(courses, 1):
        print(f"  {i}. {course}")

    try:
        choice = int(input("\n請選擇課程編號 (或按 Ctrl+C 取消): ").strip())
        if 1 <= choice <= len(courses):
            selected_course = courses[choice - 1]
            return selected_course, get_cookie_for_course(selected_course)
        else:
            print("❌ 無效的選擇")
            return None, None
    except (ValueError, KeyboardInterrupt):
        print("\n❌ 已取消")
        return None, None


# ==================== SECURITY ====================

def is_valid_url(url: str) -> bool:
    """
    驗證 URL 是否來自 PolyU 學習平台

    Args:
        url: 待驗證的 URL

    Returns:
        True 如果 URL 安全，否則 False
    """
    try:
        parsed = urlparse(url)
        # 只允許 learn.polyu.edu.hk 域名
        return parsed.netloc.endswith('learn.polyu.edu.hk') or parsed.netloc == 'learn.polyu.edu.hk'
    except Exception:
        return False


# ==================== FILE HANDLING ====================

def clean_filename(title: str, url: str = "", is_folder: bool = False) -> str:
    """
    清理檔案或資料夾名稱，防止路徑遍歷攻擊

    Args:
        title: 檔案或資料夾標題 (cleaned title)
        url: 檔案 URL (used for extension inference, ignored if folder)
        is_folder: 是否為資料夾 (if True, extension is not added)

    Returns:
        清理後的名稱
    """
    # 移除非法字元
    clean = re.sub(r'[\\/*?:"<>|]', "", title).strip()

    # 防止路徑遍歷攻擊：移除 '..' 和確保只是檔案名稱
    clean = clean.replace('..', '')  # 移除 ..
    clean = os.path.basename(clean)  # 確保只是檔案名稱，無路徑分隔符

    # 再次清理以防 basename 後仍有問題
    clean = re.sub(r'[\\/*?:"<>|]', "", clean).strip()

    if not clean:
        clean = "Untitled_Item"

    if is_folder:
        return clean

    # 推斷副檔名
    ext = DEFAULT_EXTENSION
    for pattern, extension in EXTENSION_MAP.items():
        if pattern in url.lower():
            ext = extension
            break

    # 如果標題已經包含副檔名，不重複添加
    if clean.lower().endswith(ext):
        return clean
    return f"{clean}{ext}"


# ==================== WEB SCRAPING ====================

class BlackboardSession:
    """管理 Blackboard session 和統計資訊"""

    def __init__(self, cookie: str, course_code: str):
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
            "Cookie": cookie
        })
        self.course_code = course_code
        self.visited_urls: Set[str] = set()
        # Queue format: (url, filename, relative_path)
        self.download_queue: List[Tuple[str, str, str]] = []
        self.stats = {
            "pages_visited": 0,
            "files_found": 0,
            "folders_found": 0,
            "attachments_found": 0,
        }

    def get_page(self, url: str, timeout: int = 10, retry_count: int = 0) -> Optional[BeautifulSoup]:
        """
        獲取並解析頁面

        Args:
            url: 目標 URL
            timeout: 超時時間（秒）
            retry_count: 當前重試次數（內部使用）

        Returns:
            BeautifulSoup 物件，失敗時返回 None
        """
        MAX_RETRIES = 2  # 最多重試 2 次

        # URL 安全性驗證
        if not is_valid_url(url):
            print(f"⚠️ 不安全的 URL，已跳過: {url}")
            return None

        try:
            response = self.session.get(url, timeout=timeout)
            response.raise_for_status()
            self.stats["pages_visited"] += 1
            return BeautifulSoup(response.text, "html.parser")
        except requests.Timeout:
            print(f"⏱️  連線逾時: {url}")
        except requests.HTTPError as e:
            if e.response.status_code == 401:
                if retry_count >= MAX_RETRIES:
                    print(f"❌ Cookie 刷新失敗，已達到最大重試次數 ({MAX_RETRIES})")
                    return None

                print(f"🔒 Cookie 已過期，正在嘗試自動重新獲取... (重試 {retry_count + 1}/{MAX_RETRIES})")
                try:
                    getCookie.run_cookie_fetcher()
                    load_dotenv(override=True)

                    # Update cookie in current session
                    if self.course_code is not None and self.course_code:
                         new_cookie = os.getenv(f"{self.course_code}_COOKIE")
                         # If course_code is unknown or not found, try generic COOKIE or fail
                         if not new_cookie:
                             new_cookie = os.getenv("COOKIE")

                         if new_cookie:
                             self.session.headers.update({"Cookie": new_cookie})
                             print("✅ Cookie 已更新，正在重試...")
                             return self.get_page(url, timeout, retry_count + 1)  # 遞歸重試，增加計數
                         else:
                             print(f"❌ 無法在重新獲取後找到課程 {self.course_code} 的 Cookie")
                except Exception as refresh_error:
                    print(f"❌ 自動獲取 Cookie 失敗: {refresh_error}")

            elif e.response.status_code == 403:
                print(f"🚫 無權限存取: {url}")
            else:
                print(f"❌ HTTP {e.response.status_code}: {url}")
        except requests.RequestException as e:
            print(f"❌ 網路錯誤: {e}")
        return None

    def download_file(self, url: str, filename: str, relative_path: str) -> bool:
        """
        下載單一檔案，保持目錄結構

        Args:
            url: 檔案 URL
            filename: 檔案名稱
            relative_path: 相對於課程根目錄的子路徑 (例如 "Lecture Notes/Week 1")

        Returns:
            成功返回 True，失敗返回 False
        """
        # URL 安全性驗證
        if not is_valid_url(url):
            print(f"⚠️ 不安全的 URL，已跳過: {filename}")
            return False

        try:
            # 建構完整路徑: OUTPUT_DIR / Course_Code / Relative_Path / Filename
            folder_path = os.path.join(OUTPUT_DIR, self.course_code, relative_path)
            os.makedirs(folder_path, exist_ok=True)
            file_path = os.path.join(folder_path, filename)

            # 檢查檔案是否已存在
            if os.path.exists(file_path):
                print(f"⚠️  跳過 (已存在): {os.path.join(relative_path, filename)}")
                return True

            print(f"⬇️  下載中: {filename} (in {relative_path if relative_path else 'Root'})")
            response = self.session.get(url, stream=True, timeout=30)
            response.raise_for_status()

            # 嘗試從 HTTP headers 獲取真實檔名
            if "Content-Disposition" in response.headers:
                cd = response.headers["Content-Disposition"]
                fname_match = re.findall(r'filename="?(.+?)"?(?:;|$)', cd)
                if fname_match:
                    real_name = fname_match[0].strip().strip('"')
                    file_path = os.path.join(folder_path, real_name)

            # 串流寫入檔案
            with open(file_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)

            print(f"✅ 完成: {filename}")
            return True

        except requests.Timeout:
            print(f"⏱️  下載逾時: {filename}")
        except requests.RequestException as e:
            print(f"❌ 下載失敗: {filename} ({e})")
        except IOError as e:
            print(f"❌ 檔案寫入錯誤: {filename} ({e})")
        return False


def fetch_page_items(bb_session: BlackboardSession, target_url: str, current_path: str = "") -> None:
    """
    遞歸抓取頁面中的所有檔案和資料夾連結，並保持目錄結構

    Args:
        bb_session: BlackboardSession 實例
        target_url: 目標頁面 URL
        current_path: 當前遞歸層級的相對路徑 (例如 "Lecture Notes")
    """
    # 避免重複訪問
    if target_url in bb_session.visited_urls:
        return
    bb_session.visited_urls.add(target_url)

    print(f"🔍 分析頁面: {target_url} (Path: {current_path if current_path else 'Root'})")

    soup = bb_session.get_page(target_url)
    if not soup:
        return

    # 尋找頁面中的所有項目
    items = soup.find_all("li", class_="liItem")
    if not items:
        print("   ⚠️  未找到項目 (頁面結構可能不同)")
        return

    for item in items:
        # 1. 獲取標題
        h3 = item.find("h3")
        if not h3:
            continue

        # 提取純文字標題（移除排序按鈕等元素）
        main_title = h3.get_text(" ", strip=True)
        for span in h3.find_all("span", class_="reorder"):
            main_title = main_title.replace(span.get_text(strip=True), "")
        main_title = main_title.strip()

        # 2. 檢查主連結
        main_a = h3.find("a")
        if main_a:
            href = main_a.get("href", "")
            full_url = urljoin(BASE_URL, href)

            if FILE_URL_PATTERN in href:
                # 檔案 -> 加入下載隊列 (附帶當前路徑)
                filename = clean_filename(main_title, href, is_folder=False)
                bb_session.download_queue.append((full_url, filename, current_path))
                bb_session.stats["files_found"] += 1
                print(f"   📄 發現檔案: {filename}")

            elif FOLDER_URL_PATTERN in href:
                # 資料夾 -> 遞歸抓取，並更新路徑
                folder_name = clean_filename(main_title, is_folder=True)
                next_path = os.path.join(current_path, folder_name)
                
                bb_session.stats["folders_found"] += 1
                print(f"   📂 發現資料夾: {folder_name} -> 進入分析...")
                fetch_page_items(bb_session, full_url, next_path)

        # 3. 檢查附件
        details_div = item.find("div", class_="details")
        if details_div:
            attachments = details_div.select("ul.attachments li a")
            for att in attachments:
                # 跳過課程連結圖示
                if "cmlink" in att.get("id", "") or att.find("img", class_="cmimg"):
                    continue

                att_title = att.get_text(strip=True)
                att_href = att.get("href", "")

                if FILE_URL_PATTERN in att_href:
                    full_url = urljoin(BASE_URL, att_href)
                    filename = clean_filename(att_title, att_href, is_folder=False)
                    # 附件也放在當前目錄下
                    bb_session.download_queue.append((full_url, filename, current_path))
                    bb_session.stats["attachments_found"] += 1
                    print(f"   📎 發現附件: {filename}")


def get_folder_content(bb_session: BlackboardSession, target_url: str) -> List[dict]:
    """
    獲取指定資料夾 URL 的直接內容 (僅一層，不遞歸)

    Args:
        bb_session: BlackboardSession 實例
        target_url: 目標頁面 URL

    Returns:
        List[dict]: 包含 'type', 'title', 'url' 的字典列表
    """
    content_list = []
    
    # Get page content
    soup = bb_session.get_page(target_url)
    if not soup:
        return content_list

    # Find items
    items = soup.find_all("li", class_="liItem")
    if not items:
        return content_list

    for item in items:
        h3 = item.find("h3")
        if not h3:
            continue

        # Get title
        main_title = h3.get_text(" ", strip=True)
        for span in h3.find_all("span", class_="reorder"):
            main_title = main_title.replace(span.get_text(strip=True), "")
        main_title = main_title.strip()

        # Check main link
        main_a = h3.find("a")
        if main_a:
            href = main_a.get("href", "")
            full_url = urljoin(BASE_URL, href)

            if FILE_URL_PATTERN in href:
                # Is File
                filename = clean_filename(main_title, href, is_folder=False)
                content_list.append({
                    "type": "file",
                    "title": filename,
                    "url": full_url
                })

            elif FOLDER_URL_PATTERN in href:
                # Is Folder
                folder_name = clean_filename(main_title, is_folder=True)
                content_list.append({
                    "type": "folder",
                    "title": folder_name,
                    "url": full_url
                })

        # Check attachments
        details_div = item.find("div", class_="details")
        if details_div:
            attachments = details_div.select("ul.attachments li a")
            for att in attachments:
                if "cmlink" in att.get("id", "") or att.find("img", class_="cmimg"):
                    continue

                att_title = att.get_text(strip=True)
                att_href = att.get("href", "")

                if FILE_URL_PATTERN in att_href:
                    full_url = urljoin(BASE_URL, att_href)
                    filename = clean_filename(att_title, att_href, is_folder=False)
                    content_list.append({
                        "type": "attachment", # Treat as file essentially
                        "title": filename,
                        "url": full_url
                    })

    return content_list


def process_download_queue(bb_session: BlackboardSession) -> None:
    """處理下載隊列中的所有檔案"""
    total_files = len(bb_session.download_queue)
    if total_files == 0:
        print("\n⚠️  未找到任何可下載的檔案")
        return

    print(f"\n🚀 開始下載 {total_files} 個檔案...\n")

    success_count = 0
    skip_count = 0
    fail_count = 0

    for idx, (url, filename, relative_path) in enumerate(bb_session.download_queue, 1):
        print(f"[{idx}/{total_files}] ", end="")

        # 檢查檔案是否已存在
        full_path = os.path.join(OUTPUT_DIR, bb_session.course_code, relative_path, filename)
        file_exists = os.path.exists(full_path)

        result = bb_session.download_file(url, filename, relative_path)

        if result:
            if file_exists:
                skip_count += 1  # 檔案已存在，計為跳過
            else:
                success_count += 1  # 新下載成功
        else:
            fail_count += 1  # 下載失敗

    # 顯示統計
    print("\n" + "="*50)
    print(f"📊 下載統計:")
    print(f"   ✅ 新下載: {success_count}")
    print(f"   ⏭️  跳過 (已存在): {skip_count}")
    print(f"   ❌ 失敗: {fail_count}")
    print(f"   📁 總計: {total_files}")
    print("="*50)


# ==================== MAIN PROGRAM ====================

def parse_arguments() -> argparse.Namespace:
    """解析命令列參數"""
    parser = argparse.ArgumentParser(
        description="PolyU Blackboard 課程資料下載器",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
使用範例:
  # 互動式選擇課程
  python main_improved.py

  # 指定課程代碼
  python main_improved.py --course AMA1110 --url "https://learn.polyu.edu.hk/..."

  # 列出所有可用課程
  python main_improved.py --list-courses
        """
    )

    parser.add_argument(
        "--course", "-c",
        help="課程代碼 (例如: AMA1110)"
    )
    parser.add_argument(
        "--url", "-u",
        help="Blackboard 課程頁面 URL"
    )
    parser.add_argument(
        "--list-courses", "-l",
        action="store_true",
        help="列出所有可用的課程 Cookie"
    )

    parser.add_argument(
        "--refresh", "-r",
        action="store_true",
        help="強制重新獲取 Cookie 和課程資訊"
    )

    return parser.parse_args()


def main():
    """主程式入口"""
    print("="*50)
    print("📚 PolyU Blackboard 課程資料下載器 (結構鏡像版)")
    print("="*50)

    # 解析命令列參數
    args = parse_arguments()

    # 檢查是否需要重新獲取 Cookie
    should_refresh = False
    
    # 1. 使用者強制刷新
    if args.refresh:
        should_refresh = True
        print("🔄 使用者請求刷新 Cookie...")

    # 2. cache.json 不存在或為空
    if not os.path.exists(CACHE_FILE) or os.path.getsize(CACHE_FILE) == 0:
        should_refresh = True
        print(f"⚠️  找不到緩存文件 {CACHE_FILE} (或為空)，需要獲取課程資訊...")

    # 3. 嘗試讀取課程列表，如果沒有課程，也視為需要刷新
    # 注意：這裡我們先不讀取，如果上面已經決定刷新，就不用浪費時間
    if not should_refresh:
        courses = list_available_courses()
        if not courses:
            should_refresh = True
            print("⚠️  未找到任何可用課程，需要獲取 Cookie...")

    if should_refresh:
        print("\n🚀 啟動自動獲取程序...")
        try:
            getCookie.run_cookie_fetcher()
            load_dotenv(override=True) # 重新加載環境變數
            print("✅ 環境變數與緩存已更新！")
        except Exception as e:
            print(f"❌ 無法執行 Cookie 獲取程序: {e}")
            return

    # 處理 --list-courses 選項
    if args.list_courses:
        courses = list_available_courses()
        if courses:
            print("\n📚 可用課程列表:")
            for course in courses:
                print(f"  • {course}")
        else:
            print("\n❌ 未找到任何課程 Cookie")
            print("💡 請先執行 'python getCookie.py' 獲取課程 Cookie")
        return

    # 步驟 1: 獲取 Cookie
    cookie_str = None
    selected_course_code = None

    if args.course:
        # 使用命令列指定的課程
        print(f"\n📖 使用課程: {args.course}")
        selected_course_code = args.course
        cookie_str = get_cookie_for_course(args.course)
    else:
        # 互動式選擇或使用環境變數中的 COOKIE
        cookie_str = os.getenv("COOKIE")
        if not cookie_str:
            print("\n步驟 1: 選擇課程")
            selected_course_code, cookie_str = select_course_interactive()
        else:
            # 如果是手動設置的 COOKIE，我們可能不知道課程代碼
            print("ℹ️  使用環境變數中的 COOKIE")

    if not cookie_str:
        print("\n❌ 無法獲取 Cookie，程式終止")
        return
    
    # 如果真的沒有課程代碼 (例如只設了環境變數 COOKIE)，使用預設值
    if not selected_course_code:
        selected_course_code = "Unknown_Course"

    # 步驟 2: 獲取目標 URL
    target_url = args.url
    
    if not target_url:
        # 如果有課程代碼，嘗試提供快取選項
        cached_folders = get_course_folders(selected_course_code)
        if cached_folders:
            print(f"\n步驟 2: 選擇下載目標 (課程: {selected_course_code})")
            # 直接進入快取選擇模式
            target_url = select_folder_interactive(selected_course_code)
            
            # 如果使用者取消 (回傳 None)，則結束
            if not target_url:
                return
        else:
            # 如果沒有快取資料 (或者 Unknown_Course)，提示輸入 URL
            print("\n步驟 2: 輸入課程頁面 URL")
            target_url = input("URL: ").strip()

    if not target_url:
        print("❌ 未提供 URL，程式終止")
        return
        
    print("="*50)

    # 創建 session 並開始爬取
    # 注意：這裡傳入 course_code 以便後續建立目錄結構
    bb_session = BlackboardSession(cookie_str, selected_course_code)
    
    # 處理 "ALL" (下載所有資料夾) 的情況
    if target_url == "ALL":
        print("\n📦 模式: 下載所有資料夾")
        folders = get_course_folders(selected_course_code)
        for idx, (title, url) in enumerate(folders, 1):
            # 為每個頂層資料夾建立一個起始路徑 (使用資料夾名稱)
            # 例如: course_root/Lecture Notes/
            folder_name = clean_filename(title, is_folder=True)
            print(f"\n--- 處理資料夾 [{idx}/{len(folders)}]: {title} ---")
            fetch_page_items(bb_session, url, current_path=folder_name)
    else:
        # 單一 URL 模式
        # 嘗試從快取中找到對應的資料夾標題
        folder_name = ""
        folders = get_course_folders(selected_course_code)
        for title, url in folders:
            if url == target_url:
                folder_name = clean_filename(title, is_folder=True)
                print(f"\n📂 下載資料夾: {title}")
                break

        if not folder_name:
            # 如果沒找到對應的資料夾（可能是手動輸入的 URL），使用空路徑
            print("\n🕵️ 第一階段：掃描所有檔案連結...\n")

        fetch_page_items(bb_session, target_url, current_path=folder_name)

    # 顯示掃描統計
    print("\n📊 掃描統計:")
    print(f"   📄 檔案: {bb_session.stats['files_found']}")
    print(f"   📎 附件: {bb_session.stats['attachments_found']}")
    print(f"   📂 資料夾: {bb_session.stats['folders_found']}")
    print(f"   🔍 頁面: {bb_session.stats['pages_visited']}")

    # 第二階段：下載
    if bb_session.download_queue:
        process_download_queue(bb_session)
        print("\n🎉 全部完成！")
    else:
        print("\n⚠️  未找到任何可下載的檔案。")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n❌ 使用者中斷程式")
        sys.exit(0)
    except Exception as e:
        print(f"\n❌ 發生未預期的錯誤: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)