# Blackboard Course Material Downloader
# Blackboard 課程資料下載器

[English](#english) | [繁體中文](#繁體中文)

---

<a name="english"></a>
## English

### Overview
This project is an automated tool designed to download and organize course materials from Blackboard system (`learn.xxxx.edu.hk`). It mirrors the folder structure of your courses to your local machine, ensuring you have offline access to all your lecture notes, tutorials, and assignments.

### ⚡ Quick Start

### Prerequisites
*   Python 3.x
*   Google Chrome (latest version) installed on your system.

Get started in 3 simple steps:

1.  **Clone the repository** (or download the source code):
    ```bash
    git clone <repository_url>
    cd <repository_directory>
    ```

2.  **Run It**:
   For Macos or Linux
    ```bash
    bash run.sh
    ```
   For Window
   ```bash
   run.bat
   ```


3. **First-time setup in GUI**:
   - Enter your Blackboard URL (it should be in this format `https://learn.xxxxx.edu.hk`)
   - Enter your Login ID and password (All login credentials and passwords will only be saved on your own PC.)
   - Select courses and folders to download

That's it! The app will automatically handle login, caching, and downloads.




### Features

*   **Automated Login & Cookie Management**: Uses Selenium (headless mode) to automatically log in and retrieve required cookies.
*   **Mirror Folder Structure**: Preserves the complete Blackboard folder hierarchy (e.g., `Course > Lecture Notes > Week 1`).
*   **Smart Caching**: Caches course URL structures to `cache.json` for faster subsequent runs and reduced server requests.
*   **Resume & Skip Duplicates**: Automatically detects and skips already downloaded files.
*   **Auto-Refresh**: Automatically refreshes cookies in the background when detecting expired connections (401 errors).
*   **Background Operation**: Browser operations run in the background without disrupting your workflow.

---

<a name="繁體中文"></a>
## 繁體中文

### 專案簡介
這是一個專為 Blackboard 學習管理系統（`learn.xxxx.edu.hk`）設計的自動化下載工具。它能夠將您課程的資料夾結構完整鏡像到本機電腦,確保您可以離線存取所有講義、導修課業和作業。

### ⚡ 快速開始

### 系統需求
*   Python 3.x
*   已安裝 Google Chrome 瀏覽器（最新版）

只需 3 個簡單步驟:

1.  **下載程式碼** (或複製原始碼):
    ```bash
    git clone <repository_url>
    cd <repository_directory>
    ```

2.  **執行程式**:
   macOS 或 Linux 系統
    ```bash
    bash run.sh
    ```
   Windows 系統
   ```bash
   run.bat
   ```


3. **圖形介面首次設定**:
   - 輸入您的 Blackboard 網址（格式應為 `https://learn.xxxxx.edu.hk`）
   - 輸入您的登入帳號和密碼 (所有登入憑證和密碼僅會儲存在您自己的電腦中。)
   - 選擇要下載的課程和資料夾

就這麼簡單！程式會自動處理登入、快取和下載。




### 主要功能

*   **自動登入與 Cookie 管理**: 使用 Selenium（無頭模式）自動登入並獲取所需的 Cookie。
*   **鏡像資料夾結構**: 完整保留 Blackboard 上的資料夾層級結構（例如：`課程 > Lecture Notes > Week 1`）。
*   **智慧快取**: 將課程網址結構快取至 `cache.json`，加快後續執行速度並減少伺服器請求。
*   **中斷續傳與跳過重複檔案**: 自動檢測並跳過已下載的檔案。
*   **自動更新**: 當偵測到連線過期（401 錯誤）時，自動在背景重新整理 Cookie。
*   **背景執行**: 瀏覽器操作在背景執行，不會打斷您的工作流程。
