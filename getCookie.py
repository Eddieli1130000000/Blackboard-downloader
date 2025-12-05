#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PolyU Blackboard Cookie Fetcher
使用 Selenium 自動登入並提取課程 session cookies
"""
import os
import sys
import time
import re
import json
from dotenv import load_dotenv
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait as wait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from urllib.parse import urljoin

# 載入環境變數
load_dotenv()

# 進度顯示輔助函數
def print_progress(percentage, message, detail=""):
    """顯示進度百分比和訊息

    Args:
        percentage: 進度百分比 (0-100)
        message: 主要訊息
        detail: 詳細資訊（可選）
    """
    bar_length = 40
    filled = int(bar_length * percentage / 100)
    bar = '█' * filled + '░' * (bar_length - filled)

    if detail:
        print(f"[{percentage:3d}%] {bar} {message}")
        print(f"       ↳ {detail}")
    else:
        print(f"[{percentage:3d}%] {bar} {message}")

# 設定 .env 檔案路徑
ENV_FILE = ".env"
CACHE_FILE = "cache.json"

def setup_driver():
    """Setup Chrome WebDriver with options

    使用 Selenium 4.x 內建的 Selenium Manager 自動管理 ChromeDriver
    無需手動安裝或使用 webdriver_manager

    針對 macOS ARM64 優化:
    - 使用新版 headless 模式
    - 停用 GPU 加速
    - 減少記憶體消耗
    """
    chrome_options = Options()

    # Headless 模式設定
    chrome_options.add_argument('--headless=new')  # 新版 headless (更穩定)
    chrome_options.add_argument('--no-sandbox')
    chrome_options.add_argument('--disable-dev-shm-usage')
    chrome_options.add_argument('--window-size=720,1080')

    # 停用 GPU 和渲染加速 (macOS headless 穩定性)
    chrome_options.add_argument('--disable-gpu')
    chrome_options.add_argument('--disable-software-rasterizer')

    # 減少記憶體和資源消耗
    chrome_options.add_argument('--single-process')
    chrome_options.add_argument('--disable-extensions')
    chrome_options.add_argument('--disable-background-networking')

    # 反自動化檢測
    chrome_options.add_argument('--disable-blink-features=AutomationControlled')
    chrome_options.add_experimental_option("excludeSwitches", ["enable-automation", "enable-logging"])
    chrome_options.add_experimental_option('useAutomationExtension', False)

    # Selenium 4.6+ 會自動管理 ChromeDriver
    driver = webdriver.Chrome(options=chrome_options)
    return driver

def save_to_env(key, value):
    """將變數寫入 .env 檔案，如果存在則更新"""
    lines = []
    if os.path.exists(ENV_FILE):
        with open(ENV_FILE, "r", encoding="utf-8") as f:
            lines = f.readlines()

    new_lines = []
    key_found = False
    
    # 建立完整的 key=value 字串
    entry = f"{key}={value}\n"

    for line in lines:
        if line.startswith(f"{key}="):
            new_lines.append(entry)
            key_found = True
        else:
            new_lines.append(line)
    
    if not key_found:
        if new_lines and not new_lines[-1].endswith('\n'):
            new_lines.append('\n')
        new_lines.append(entry)

    with open(ENV_FILE, "w", encoding="utf-8") as f:
        f.writelines(new_lines)
    print(f"💾 已保存至 {ENV_FILE}: {key}")

def update_cache_file(course_code, course_name, urls_data):
    """Updates the cache.json file with the new course data."""
    data = {}
    if os.path.exists(CACHE_FILE):
        try:
            with open(CACHE_FILE, 'r', encoding='utf-8') as f:
                data = json.load(f)
        except Exception as e:
            print(f"⚠️ Failed to read {CACHE_FILE}, creating new one. Error: {e}")
            data = {}
    
    # Structure: key is course_code
    data[course_code] = {
        "name": course_name,
        "urls": urls_data
    }
    
    try:
        with open(CACHE_FILE, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=4, ensure_ascii=False)
        print(f"💾 Saved to {CACHE_FILE}: {course_code}")
    except Exception as e:
        print(f"❌ Failed to save to {CACHE_FILE}: {e}")

def extract_course_code(text):
    """從 Course ID (如 AMA1110_20251_E) 提取代碼"""
    if not text:
        return "UNKNOWN"

    text = text.strip()
    
    # 直接清理特殊字元，保留完整 ID 以區分不同班級 (例如 Group A, Group B)
    # 只保留英數和底線
    clean_text = re.sub(r'[^A-Z0-9_]', '_', text.upper())
    
    # 避免過長 (例如超過 50 字元)，但 15 實在太短了
    # 同時移除重複的底線
    clean_text = re.sub(r'_+', '_', clean_text).strip('_')
    
    return clean_text[:50]

def collect_course_urls(driver, base_url=None):
    """
    收集課程頁面中所有資料夾 URLs
    增加錯誤處理防止 ChromeDriver 崩潰

    Args:
        base_url: Blackboard 基礎 URL，如果為 None 則從環境變數讀取

    Returns:
        list: [(title, url), ...] 格式的列表
    """
    if base_url is None:
        base_url = os.getenv('BLACKBOARD_URL', 'https://learn.polyu.edu.hk').strip()

    urls_with_titles = []

    try:
        # 等待 Course Menu 載入，增加超時處理
        try:
            wait(driver, 10).until(
                EC.presence_of_element_located((By.ID, "courseMenuPalette_contents"))
            )
        except TimeoutException:
            print(f"   ⚠️ 課程選單載入超時，跳過此課程")
            return []

        # 檢查 driver 是否仍然有效
        try:
            driver.current_url
        except Exception as e:
            print(f"   ⚠️ ChromeDriver 連接失效: {e}")
            return []

        # 找出所有 menu items
        try:
            menu_items = driver.find_elements(By.CSS_SELECTOR, "#courseMenuPalette_contents li a")
        except Exception as e:
            print(f"   ⚠️ 無法找到選單項目: {e}")
            return []

        for item in menu_items:
            try:
                href = item.get_attribute("href")

                # 只收集 listContent.jsp 類型的 URL (資料夾)
                if href and "listContent.jsp" in href:
                    # 提取 title
                    try:
                        span = item.find_element(By.TAG_NAME, "span")
                        title = span.get_attribute("title") or span.text.strip()
                    except:
                        title = item.text.strip()

                    # 確保是完整 URL
                    full_url = urljoin(base_url, href)

                    if title:  # 只添加有標題的項目
                        urls_with_titles.append((title, full_url))

            except Exception as e:
                # 靜默跳過單個項目錯誤
                continue

    except Exception as e:
        print(f"   ⚠️ 收集 URLs 時發生錯誤: {e}")
        import traceback
        traceback.print_exc()

    return urls_with_titles

def run_cookie_fetcher(progress_callback=None, log_callback=None):
    """
    執行 Cookie 獲取主流程

    Args:
        progress_callback: 進度回調函數 callback(percentage, message)
        log_callback: 日誌回調函數 callback(message)
    """
    def emit_progress(percentage, message, detail=""):
        """發送進度更新"""
        full_message = f"{message} - {detail}" if detail else message
        if progress_callback:
            progress_callback(percentage, full_message)
        if log_callback:
            log_callback(full_message)
        # 也輸出到控制台（CLI 模式）
        if not progress_callback:
            print_progress(percentage, message, detail)

    def emit_log(message):
        """發送日誌訊息"""
        if log_callback:
            log_callback(message)
        else:
            print(message)
    emit_log("\n" + "="*80)
    emit_log("🚀 Blackboard Cookie Fetcher 啟動")
    emit_log("="*80 + "\n")

    # 階段 1: 初始化 (0-10%)
    emit_progress(0, "初始化", "啟動 Chrome 瀏覽器...")
    driver = setup_driver()
    emit_progress(5, "初始化", "瀏覽器啟動成功")

    try:
        # 讀取 Blackboard URL
        blackboard_url = os.getenv('BLACKBOARD_URL', '').strip()
        if not blackboard_url:
            emit_log("\n❌ 未設定 BLACKBOARD_URL")
            emit_log("請在 .env 檔案中設定 BLACKBOARD_URL (例如: https://learn.polyu.edu.hk)")
            return

        # 階段 2: 載入登入頁面 (10-15%)
        emit_progress(10, "載入登入頁面", f"連接到 {blackboard_url}...")
        target_url = f"{blackboard_url}/ultra/course"
        driver.get(target_url)
        emit_progress(15, "載入登入頁面", "登入頁面載入完成")

        try:
            # 檢查環境變數
            email = os.getenv('NETID')
            password = os.getenv('NETPASSWORD')

            if not email or not password:
                emit_log("\n❌ 未設定 NETID 或 NETPASSWORD")
                return

            # 階段 3: 登入流程 (15-30%)
            emit_progress(18, "登入流程", f"填入 NETID: {email[:4]}****")
            netid_field = driver.find_element(By.XPATH, '//*[@id="userNameInput"]')
            netid_field.clear()
            netid_field.send_keys(email)

            emit_progress(21, "登入流程", "填入密碼 ****")
            password_field = driver.find_element(By.XPATH, '//*[@id="passwordInput"]')
            password_field.clear()
            password_field.send_keys(password)

            emit_progress(24, "登入流程", "點擊登入按鈕...")
            login_button = driver.find_element(By.XPATH, '//*[@id="submitButton"]')
            login_button.click()

            emit_progress(27, "登入流程", "等待身份驗證...")

        except Exception as e:
            error_msg = str(e)

            # 簡化錯誤訊息，只顯示關鍵資訊
            if "Unable to locate element" in error_msg or "no such element" in error_msg:
                emit_log("\n❌ 登入失敗：無法定位登入元素")
            elif "timeout" in error_msg.lower():
                emit_log("\n❌ 登入失敗：連線逾時")
            else:
                emit_log(f"\n❌ 登入失敗：{error_msg.split(':')[0] if ':' in error_msg else error_msg[:100]}")

            emit_log("\n💡 建議動作：")
            emit_log("   1. 請稍後再試一次")
            emit_log("   2. 確認網路連線正常")
            emit_log("   3. 確認 Blackboard URL、NetID 和密碼正確")
            emit_log("   4. 如果問題持續，請檢查 Blackboard 網站是否正常運作")
            return

        # 階段 4: 等待登入完成 (30-35%)
        emit_progress(30, "等待登入完成", "偵測課程列表載入狀態...")

        try:
            wait(driver, 60).until(
                EC.presence_of_element_located((By.XPATH, "//article[@data-course-id]"))
            )
            emit_progress(35, "登入成功", "✅ 已偵測到課程列表")
        except Exception as e:
            emit_log("\n⚠️ 自動登入可能失敗或逾時 (未偵測到課程列表)")

        # 階段 5: 掃描課程列表 (35-40%)
        emit_progress(36, "掃描課程列表", "等待頁面載入...")
        
        courses = []
        seen_ids = set()

        emit_progress(37, "掃描課程列表", "滾動頁面加載課程...")
        # 找出目前頁面上所有 course card，強迫瀏覽器滾動到它們
        MAX_SCROLL_ITEMS = 50  # 最多滾動 50 個項目，防止無限迴圈
        try:
            articles = driver.find_elements(By.XPATH, "//article[@data-course-id]")
            if articles:
                scroll_count = 0
                for i in articles:
                    if scroll_count >= MAX_SCROLL_ITEMS:
                        emit_log(f"⚠️ 已達到最大滾動次數 ({MAX_SCROLL_ITEMS})，停止滾動")
                        break
                    driver.execute_script("arguments[0].scrollIntoView(true);", i)
                    time.sleep(0.5)  # 減少等待時間，提升效率
                    scroll_count += 1
        except Exception as e:
            emit_log(f"⚠️ 元素滾動失敗: {e}")

        # --- 策略: Ultra 列表 (New UI) ---
        # 根據你提供的 HTML，課程被包在 <article> 標籤中
        articles = driver.find_elements(By.XPATH, "//article[@data-course-id]")
        
        for art in articles:
            try:
                cid = art.get_attribute("data-course-id")
                if not cid or cid in seen_ids: continue
                
                # 檢查是否為無效連結 (例如未開放的課程)
                css_classes = art.get_attribute("class")
                is_inactive = "inactive-link" in css_classes

                # 提取課程名稱 (修正後的 Selector: js-course-title-element)
                try:
                    name_el = art.find_element(By.XPATH, ".//h4[contains(@class, 'js-course-title-element')]")
                    name_text = name_el.text.strip()
                except:
                    # Fallback: 嘗試找任何 h4
                    try:
                        name_text = art.find_element(By.TAG_NAME, "h4").text.strip()
                    except:
                        name_text = "Unknown Course"

                # 提取顯示 ID (例如 AMA1110_20251_E)
                # 這通常位於 .course-id class 中
                display_id = ""
                try:
                    display_id_el = art.find_element(By.CLASS_NAME, "course-id")
                    display_id = display_id_el.text.strip()
                except:
                    pass

                # 構建標準進入 URL (使用動態 base_url)
                url = f"{blackboard_url}/webapps/blackboard/execute/courseMain?course_id={cid}"
                
                seen_ids.add(cid)
                
                # 優先使用 display_id 來提取代碼
                code_source = display_id if display_id else name_text
                
                # 顯示名稱增加狀態標記
                status_prefix = "[🔒鎖定] " if is_inactive else ""
                full_name_display = f"{status_prefix}[{display_id}] {name_text}" if display_id else f"{status_prefix}{name_text}"

                if not is_inactive:
                    courses.append({
                        "name": full_name_display, 
                        "url": url, 
                        "code_source": code_source
                    })
                else:
                    # 如果你想看鎖定的課程，可以把這行註解掉
                    emit_log(f"   (跳過無效課程: {full_name_display})")

            except Exception as e:
                emit_log(f"   (解析項目時發生錯誤: {e})")
                continue

        emit_progress(39, "課程解析完成", f"找到 {len(courses)} 個有效課程")

        if not courses:
            emit_log("❌ 找不到任何有效課程連結。請確認頁面是否完全載入。")
            return

        emit_log(f"\n🎉 找到 {len(courses)} 個有效課程，開始自動抓取 Cookie...\n")

        # 階段 6: Cookie 收集 (40-100%)
        # 每個課程佔用 60% / 課程數量
        progress_per_course = 60 / len(courses) if courses else 0
        base_progress = 40

        for idx, course in enumerate(courses):
            current_progress = int(base_progress + (idx * progress_per_course))
            emit_progress(current_progress, f"處理課程 [{idx+1}/{len(courses)}]", course['name'])

            try:
                driver.get(course['url'])

                # 簡單等待頁面元素載入，確保 Cookie 已設置
                try:
                    wait(driver, 10).until(EC.presence_of_element_located((By.ID, "courseMenuPalette_contents")))
                except TimeoutException:
                    emit_log(f"   ⚠️ 頁面元素載入超時，嘗試繼續...")
                    time.sleep(3)  # Fallback wait
                except Exception as e:
                    emit_log(f"   ⚠️ 等待頁面載入時發生錯誤: {e}")

                # 獲取 Cookie
                selenium_cookies = driver.get_cookies()
                cookie_string = "; ".join([f"{c['name']}={c['value']}" for c in selenium_cookies])

                # 生成變數名稱
                course_code = extract_course_code(course['code_source'])
                env_var_name = f"{course_code}_COOKIE"

                # 保存 Cookie
                save_to_env(env_var_name, cookie_string)
                emit_log(f"   ✅ Cookie 已保存: {env_var_name}")

                # 收集課程資料夾 URLs
                emit_log(f"   📁 收集課程資料夾 URLs...")
                course_urls = collect_course_urls(driver, blackboard_url)

                # Convert to list of dicts for JSON (空列表也保存)
                urls_data = [{"content": title, "url": url} for title, url in course_urls]
                update_cache_file(course_code, course['name'], urls_data)

                if course_urls:
                    emit_log(f"   ✅ 找到 {len(course_urls)} 個資料夾 (Saved to {CACHE_FILE})")
                else:
                    emit_log(f"   ⚠️ 未找到資料夾 URLs (已保存空列表到 {CACHE_FILE})")

                # 稍微暫停一下，避免過快請求被偵測異常
                time.sleep(0.5)

            except Exception as e:
                emit_log(f"   ❌ 處理失敗: {e}")
                continue

        # 完成
        emit_progress(100, "完成", "✅ 所有課程處理完成！")
        emit_log("\n✅ 所有課程處理完成！瀏覽器將關閉。")
        time.sleep(1)

    except Exception as e:
        emit_log(f"\n❌ 發生錯誤: {e}")
    finally:
        driver.quit()

if __name__ == "__main__":
    run_cookie_fetcher()