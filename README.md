# PolyU Blackboard Course Material Downloader
# PolyU Blackboard 課程資料下載器

[English](#english) | [繁體中文](#繁體中文)

---

<a name="english"></a>
## English

### Overview
This project is an automated tool designed to download and organize course materials from the Hong Kong Polytechnic University (PolyU) Blackboard system (`learn.polyu.edu.hk`). It mirrors the folder structure of your courses to your local machine, ensuring you have offline access to all your lecture notes, tutorials, and assignments.

### ⚡ Quick Start

Get started in 3 simple steps:

1. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

2. **Run the GUI application**:

   **Option A - Use launcher script (Recommended)**:
   - **macOS/Linux**: `./run.sh`
   - **Windows**: `run.bat`

   The launcher script will automatically:
   - Create a virtual environment
   - Install dependencies
   - Run the application

   **Option B - Direct Python**:
   ```bash
   python main.py
   ```

3. **First-time setup**:
   - Enter your Blackboard URL (e.g., `https://learn.polyu.edu.hk`)
   - Enter your NetID and password
   - Click "Refresh Cookies" to load your courses
   - Select courses and folders to download

That's it! The app will automatically handle login, caching, and downloads.

### Key Features
*   **Automatic Login & Cookie Fetching**: Uses Selenium (in headless mode) to automatically log in and retrieve session cookies.
*   **Structure Mirroring**: Preserves the exact folder hierarchy from Blackboard (e.g., `Course > Lecture Notes > Week 1`).
*   **Smart Caching**: Caches course URLs locally (`cache.json`) to speed up subsequent runs and reduce server requests.
*   **Resumable Downloads**: Automatically skips files that have already been downloaded to prevent duplicates.
*   **Auto-Recovery**: Automatically detects expired sessions (401 errors) and refreshes cookies in the background.
*   **Headless Operation**: The browser runs in the background without popping up windows.

### Prerequisites
*   Python 3.x
*   Google Chrome (latest version) installed on your system.

### Installation

1.  **Clone the repository** (or download the source code):
    ```bash
    git clone <repository_url>
    cd <repository_directory>
    ```

2.  **Install Dependencies**:
    ```bash
    pip install -r requirements.txt
    ```

### Configuration

Create a file named `.env` in the root directory of the project. Add your PolyU NetID and Password. This file is used to authenticate with Blackboard.

**`.env` file format:**
```ini
NETID=your_net_id
NETPASSWORD=your_password
```
*(Replace `your_net_id` and `your_password` with your actual credentials)*

### Usage

#### 1. Standard Run (Interactive Mode)
The most common way to use the downloader. It will guide you through selecting a course and a folder to download.
```bash
python main.py
```
*   If it's your first time or cookies are expired, it will automatically launch the background login process.
*   Follow the on-screen prompts to select a course.

#### 2. Force Refresh Cookies
If you suspect your session is invalid or want to update the course list:
```bash
python main.py --refresh
```

#### 3. List Available Courses
To see a list of courses currently cached or available:
```bash
python main.py --list-courses
```

#### 4. Download Specific Course via Command Line
You can automate the download of a specific course if you know its code (as listed in `--list-courses`):
```bash
python main.py --course AMA1110
```

### Project Structure
*   `main.py`: The main entry point. Handles logic, downloading, and CLI arguments.
*   `getCookie.py`: Handles Selenium automation for logging in and fetching cookies/URLs.
*   `PolyU_Course_Materials/`: The output directory where downloaded files are stored.
*   `cache.json`: Stores course structures and URLs to improve performance.
*   `.env`: Stores your credentials (keep this file private!).

---

<a name="繁體中文"></a>
## 繁體中文

### 專案簡介
這是一個為香港理工大學 (PolyU) Blackboard 系統 (`learn.polyu.edu.hk`) 設計的自動化下載工具。它能夠將 Blackboard 上的課程資料（如講義、導修課業、作業等）按原本的資料夾結構下載到您的電腦中，方便離線閱讀與備份。

### ⚡ 快速開始

只需 3 個簡單步驟：

1. **安裝依賴套件**:
   ```bash
   pip install -r requirements.txt
   ```

2. **執行圖形介面程式**:

   **選項 A - 使用啟動腳本（推薦）**:
   - **macOS/Linux**: `./run.sh`
   - **Windows**: `run.bat`

   啟動腳本會自動：
   - 建立虛擬環境
   - 安裝依賴套件
   - 執行應用程式

   **選項 B - 直接使用 Python**:
   ```bash
   python main.py
   ```

3. **首次設定**:
   - 輸入您的 Blackboard 網址（例如：`https://learn.polyu.edu.hk`）
   - 輸入您的 NetID 和密碼
   - 點擊「刷新 Cookie」載入課程列表
   - 選擇要下載的課程和資料夾

就這麼簡單！程式會自動處理登入、快取和下載。

### 主要功能
*   **自動登入與 Cookie 獲取**: 使用 Selenium（無頭模式/Headless）自動登入並獲取連線所需的 Cookie。
*   **目錄結構鏡像**: 完整保留 Blackboard 上的資料夾層級結構（例如：`課程 > Lecture Notes > Week 1`）。
*   **智慧快取**: 將課程網址結構快取至 `cache.json`，加快後續執行速度並減少伺服器請求。
*   **中斷續傳/跳過重複**: 自動檢測並跳過已下載的檔案，避免重複下載。
*   **自動修復**: 當偵測到連線過期 (401 錯誤) 時，自動在背景重新整理 Cookie。
*   **背景執行**: 瀏覽器操作在背景執行，不會彈出視窗打擾使用者。

### 系統需求
*   Python 3.x
*   已安裝 Google Chrome 瀏覽器（最新版）。

### 安裝教學

1.  **下載程式碼**:
    ```bash
    git clone <repository_url>
    cd <repository_directory>
    ```

2.  **安裝依賴套件**:
    ```bash
    pip install -r requirements.txt
    ```

### 設定

在專案根目錄下建立一個名為 `.env` 的檔案，並填入您的 PolyU NetID 和密碼。此檔案將用於登入 Blackboard。

**`.env` 檔案格式:**
```ini
NETID=your_net_id
NETPASSWORD=your_password
```
*(請將 `your_net_id` 和 `your_password` 替換為您真實的帳號密碼)*

### 使用方法

#### 1. 一般執行 (互動模式)
這是最常用的方式。程式會引導您選擇要下載的課程與資料夾。
```bash
python main.py
```
*   如果是首次執行或 Cookie 已過期，程式會自動啟動背景登入程序。
*   請依照螢幕提示選擇課程。

#### 2. 強制重新整理 Cookie
如果您懷疑連線已失效，或想要更新課程列表：
```bash
python main.py --refresh
```

#### 3. 列出可用課程
查看目前已快取或可用的課程列表：
```bash
python main.py --list-courses
```

#### 4. 透過指令下載指定課程
如果您知道課程代碼（可透過 `--list-courses` 查看），可以直接指定下載：
```bash
python main.py --course AMA1110
```

### 專案結構
*   `main.py`: 主程式。負責核心邏輯、檔案下載與處理指令參數。
*   `getCookie.py`: 負責 Selenium 自動化操作，執行登入並獲取 Cookie 與網址。
*   `PolyU_Course_Materials/`: 下載後的檔案預設儲存目錄。
*   `cache.json`: 儲存課程結構與網址的快取檔，用於提升效能。
*   `.env`: 儲存您的帳號密碼（請妥善保管此檔案，切勿外流！）。
