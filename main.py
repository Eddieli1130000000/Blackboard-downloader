#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PolyU Blackboard Course Downloader GUI
Modernized with PyQt6, qtawesome, and pyqtdarktheme.
"""

import sys
import os
from typing import List, Tuple, Dict, Set
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QListWidget, QTextEdit, QProgressBar, QLabel,
    QGroupBox, QMessageBox, QDialog, QLineEdit, QFormLayout,
    QStatusBar, QSplitter, QCheckBox, QFileDialog, QTreeWidget, QTreeWidgetItem,
    QToolBar, QComboBox, QMenu, QWidgetAction, QFrame, QSizePolicy
)
from PyQt6.QtCore import QThread, pyqtSignal, Qt, QTimer, QSize, QSettings
from PyQt6.QtGui import QFont, QAction, QIcon
from dotenv import load_dotenv, set_key

import qtawesome as qta
import qdarktheme

# Import existing modules
import getCookie
import core as downloader

load_dotenv()

# --- Constants & Configuration ---
APP_TITLE = "Blackboard Downloader"
VERSION = "2.1"

# --- Utils ---
def get_icon(name: str, color: str = None) -> QIcon:
    """Helper to get icons with consistent styling"""
    if color is None:
        return qta.icon(name)
    return qta.icon(name, color=color)

# --- Threads ---

class CookieFetcherThread(QThread):
    """Background thread for fetching cookies via Selenium"""
    progress_update = pyqtSignal(int, str)
    log_message = pyqtSignal(str)
    operation_complete = pyqtSignal(bool, str)

    def run(self):
        try:
            self.log_message.emit("🚀 Starting Cookie Fetcher...")
            
            def progress_callback(percentage, message):
                self.progress_update.emit(percentage, message)

            def log_callback(message):
                self.log_message.emit(message)

            getCookie.run_cookie_fetcher(
                progress_callback=progress_callback,
                log_callback=log_callback
            )

            self.progress_update.emit(100, "Cookies updated successfully!")
            self.log_message.emit("✅ All cookies refreshed.")
            self.operation_complete.emit(True, "Cookies refreshed successfully!")
            load_dotenv()

        except Exception as e:
            error_msg = f"Cookie fetch failed: {str(e)}"
            self.log_message.emit(f"❌ {error_msg}")
            self.operation_complete.emit(False, error_msg)


class DownloaderThread(QThread):
    """Background thread for downloading course materials"""
    progress_update = pyqtSignal(int, str)
    log_message = pyqtSignal(str)
    operation_complete = pyqtSignal(bool, str)
    download_stats = pyqtSignal(dict)

    # Modified to accept a dictionary of tasks: {course_code: {url: {'title': ..., 'type': ..., 'path': ...}}}
    def __init__(self, tasks: Dict[str, Dict[str, dict]]):
        super().__init__()
        self.tasks = tasks
        self.stop_requested = False

    def stop(self):
        self.stop_requested = True
        self.log_message.emit("⚠️ Cancellation requested...")

    def run(self):
        try:
            total_courses = len(self.tasks)
            current_course_idx = 0
            
            self.log_message.emit(f"📥 Starting Batch Download ({total_courses} courses)...")

            for course_code, items in self.tasks.items():
                if self.stop_requested:
                    break
                    
                current_course_idx += 1
                self.process_course(course_code, items, current_course_idx, total_courses)

            if self.stop_requested:
                 self.operation_complete.emit(False, "Cancelled by user.")
            else:
                 self.operation_complete.emit(True, "All downloads completed!")

        except Exception as e:
            error_msg = f"Global Error: {str(e)}"
            self.log_message.emit(f"❌ {error_msg}")
            self.operation_complete.emit(False, error_msg)

    def process_course(self, course_code, items, current_idx, total_courses):
        try:
            prefix = f"[{current_idx}/{total_courses}] {course_code}"
            self.log_message.emit(f"{prefix}: Initializing...")
            self.progress_update.emit(0, f"{prefix}: Starting...")

            cookie_str = downloader.get_cookie_for_course(course_code)
            if not cookie_str:
                self.log_message.emit(f"❌ {prefix}: No cookie found. Skipping.")
                return

            bb_session = downloader.BlackboardSession(cookie_str, course_code)

            # Separate folders and files
            folders = []
            files = []
            
            for url, info in items.items():
                if info['type'] == 'folder':
                    folders.append((info['title'], url, info.get('path', '')))
                else:
                    files.append((info['title'], url, info.get('path', '')))

            total_items = len(folders) + len(files)
            
            # Phase 1: Scan Folders
            for idx, (title, url, path) in enumerate(folders):
                if self.stop_requested: return
                
                # If path is empty (root level folder from sidebar), use title
                if not path:
                    folder_name = downloader.clean_filename(title, is_folder=True)
                else:
                    # Path already includes title if coming from tree traversal
                    folder_name = path

                self.log_message.emit(f"{prefix}: Scanning folder '{title}'")
                downloader.fetch_page_items(bb_session, url, current_path=folder_name)
                
                prog = int((idx + 1) / total_items * 40)
                self.progress_update.emit(prog, f"{prefix}: Scanning...")

            # Phase 1.5: Add selected files directly
            for title, url, path in files:
                if self.stop_requested: return
                filename = downloader.clean_filename(title, url, is_folder=False)
                bb_session.download_queue.append((url, filename, path))
                self.log_message.emit(f"{prefix}: Added file '{filename}' to queue")

            # Phase 2: Download
            total_files = len(bb_session.download_queue)
            if total_files > 0:
                self.log_message.emit(f"{prefix}: Downloading {total_files} files...")
                
                success_count = 0
                for idx, (url, filename, relative_path) in enumerate(bb_session.download_queue, 1):
                    if self.stop_requested: return

                    self.log_message.emit(f"{prefix}: Downloading {filename}")
                    if bb_session.download_file(url, filename, relative_path):
                        success_count += 1
                    
                    prog = 40 + int((idx / total_files) * 60)
                    self.progress_update.emit(prog, f"{prefix}: Downloading {idx}/{total_files}")
                
                self.log_message.emit(f"✅ {prefix}: Complete. ({success_count}/{total_files} files)")
            else:
                self.log_message.emit(f"⚠️ {prefix}: No files found.")

        except Exception as e:
            self.log_message.emit(f"❌ {course_code} Error: {str(e)}")


class ContentFetcherThread(QThread):
    """Fetches folder content for lazy loading"""
    content_ready = pyqtSignal(list, QTreeWidgetItem) # items, parent_item
    
    def __init__(self, course_code, url, parent_item):
        super().__init__()
        self.course_code = course_code
        self.url = url
        self.parent_item = parent_item

    def run(self):
        try:
            cookie = downloader.get_cookie_for_course(self.course_code)
            if not cookie:
                return
            session = downloader.BlackboardSession(cookie, self.course_code)
            items = downloader.get_folder_content(session, self.url)
            self.content_ready.emit(items, self.parent_item)
        except Exception as e:
            print(f"Error fetching content: {e}")

# --- Dialogs ---

class SettingsDialog(QDialog):
    """Settings Dialog"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Settings")
        self.setMinimumWidth(450)
        self.setup_ui()
        self.load_settings()

    def setup_ui(self):
        layout = QFormLayout()
        layout.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

        # Blackboard URL
        self.blackboard_url_input = QLineEdit()
        self.blackboard_url_input.setPlaceholderText("e.g., https://learn.polyu.edu.hk")
        self.blackboard_url_input.setMinimumWidth(400)
        layout.addRow("Blackboard URL:", self.blackboard_url_input)

        # NetID
        self.netid_input = QLineEdit()
        self.netid_input.setPlaceholderText("Your Institution NetID")
        layout.addRow("NetID:", self.netid_input)

        # Password
        self.password_input = QLineEdit()
        self.password_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.password_input.setPlaceholderText("Password")
        
        self.show_password_btn = QPushButton()
        self.show_password_btn.setIcon(qta.icon('fa5s.eye'))
        self.show_password_btn.setCheckable(True)
        self.show_password_btn.setFixedSize(30, 30)
        self.show_password_btn.toggled.connect(self.toggle_password)
        
        pwd_layout = QHBoxLayout()
        pwd_layout.addWidget(self.password_input)
        pwd_layout.addWidget(self.show_password_btn)
        layout.addRow("Password:", pwd_layout)

        # Download Path
        self.download_path_input = QLineEdit()
        self.download_path_input.setReadOnly(True)
        browse_btn = QPushButton()
        browse_btn.setIcon(qta.icon('fa5s.folder-open'))
        browse_btn.clicked.connect(self.browse_path)
        
        path_layout = QHBoxLayout()
        path_layout.addWidget(self.download_path_input)
        path_layout.addWidget(browse_btn)
        layout.addRow("Download Path:", path_layout)

        # Theme Selector
        self.theme_combo = QComboBox()
        self.theme_combo.addItems(["Auto", "Dark", "Light"])
        layout.addRow("Theme:", self.theme_combo)

        # Buttons
        btn_box = QHBoxLayout()
        btn_box.addStretch()
        
        save_btn = QPushButton("Save")
        save_btn.setIcon(qta.icon('fa5s.save'))
        save_btn.clicked.connect(self.save_settings)
        
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        
        btn_box.addWidget(save_btn)
        btn_box.addWidget(cancel_btn)
        
        main_layout = QVBoxLayout()
        main_layout.addLayout(layout)
        main_layout.addSpacing(10)
        main_layout.addLayout(btn_box)
        
        self.setLayout(main_layout)

    def toggle_password(self, checked):
        if checked:
            self.password_input.setEchoMode(QLineEdit.EchoMode.Normal)
            self.show_password_btn.setIcon(qta.icon('fa5s.eye-slash'))
        else:
            self.password_input.setEchoMode(QLineEdit.EchoMode.Password)
            self.show_password_btn.setIcon(qta.icon('fa5s.eye'))

    def browse_path(self):
        path = QFileDialog.getExistingDirectory(self, "Select Download Folder")
        if path:
            self.download_path_input.setText(path)

    def load_settings(self):
        self.blackboard_url_input.setText(os.getenv('BLACKBOARD_URL', ''))
        self.netid_input.setText(os.getenv('NETID', ''))
        self.password_input.setText(os.getenv('NETPASSWORD', ''))
        self.download_path_input.setText(downloader.OUTPUT_DIR)

        # Load theme setting from QSettings
        settings = QSettings("PolyU", "BlackboardDownloader")
        current_theme = settings.value("theme", "Auto")
        self.theme_combo.setCurrentText(current_theme)

    def save_settings(self):
        blackboard_url = self.blackboard_url_input.text().strip()
        netid = self.netid_input.text().strip()
        password = self.password_input.text().strip()
        download_path = self.download_path_input.text().strip()
        theme = self.theme_combo.currentText()

        # Validate required fields
        if not blackboard_url or not netid or not password:
            QMessageBox.warning(self, "Missing Info", "Blackboard URL, NetID, and Password are required.")
            return

        # Validate URL format
        if not blackboard_url.startswith(('http://', 'https://')):
            QMessageBox.warning(self, "Invalid URL", "Blackboard URL must start with http:// or https://")
            return

        env_file = ".env"
        if not os.path.exists(env_file):
            open(env_file, 'w').close()

        set_key(env_file, "BLACKBOARD_URL", blackboard_url)
        set_key(env_file, "NETID", netid)
        set_key(env_file, "NETPASSWORD", password)
        downloader.OUTPUT_DIR = download_path

        # Save theme preference
        settings = QSettings("PolyU", "BlackboardDownloader")
        settings.setValue("theme", theme)

        load_dotenv(override=True)
        self.accept()

# --- Main Window ---

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_TITLE)
        self.setMinimumSize(1000, 700)

        self.cookie_thread = None
        self.downloader_thread = None
        self.auto_refresh_attempted = False

        # Global Selection Store: {course_code: {url: {'title': ..., 'type': ..., 'path': ...}}}
        self.global_selection: Dict[str, Dict[str, dict]] = {}

        self.init_theme()
        self.setup_ui()

        # Check required settings before loading courses
        self.check_required_settings()

    def init_theme(self):
        settings = QSettings("PolyU", "BlackboardDownloader")
        theme_mode = settings.value("theme", "Auto").lower()
        
        if theme_mode == "auto":
            theme_mode = "dark"
            
        try:
            stylesheet = qdarktheme.load_stylesheet(theme=theme_mode)
            if QApplication.instance():
                QApplication.instance().setStyleSheet(stylesheet)
        except Exception as e:
            print(f"Theme Error: {e}")

    def setup_ui(self):
        # 1. Main Container
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(10, 10, 10, 10)
        main_layout.setSpacing(5)

        # 2. Splitter
        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        
        # --- Left Panel: Courses ---
        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 0, 0)
        
        course_header = QHBoxLayout()
        course_label = QLabel("Courses")
        course_label.setFont(QFont("Arial", 14, QFont.Weight.Bold))
        course_header.addWidget(course_label)
        course_header.addStretch()
        
        refresh_btn = QPushButton()
        refresh_btn.setIcon(qta.icon('fa5s.sync-alt'))
        refresh_btn.setToolTip("Refresh Cookies")
        refresh_btn.clicked.connect(self.refresh_cookies)
        course_header.addWidget(refresh_btn)
        
        settings_btn = QPushButton()
        settings_btn.setIcon(qta.icon('fa5s.cog'))
        settings_btn.setToolTip("Settings")
        settings_btn.clicked.connect(self.show_settings)
        course_header.addWidget(settings_btn)
        
        left_layout.addLayout(course_header)

        self.course_list = QListWidget()
        self.course_list.setFont(QFont("Arial", 13))
        self.course_list.currentItemChanged.connect(self.on_course_selected)
        left_layout.addWidget(self.course_list)
        
        self.splitter.addWidget(left_panel)

        # --- Right Panel: Content ---
        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(10, 0, 0, 0)

        self.course_title_label = QLabel("Select a Course")
        self.course_title_label.setFont(QFont("Arial", 14, QFont.Weight.Bold))
        right_layout.addWidget(self.course_title_label)

        # Content Tree
        self.content_tree = QTreeWidget()
        self.content_tree.setHeaderLabels(["Name", "Type"])
        self.content_tree.setColumnWidth(0, 400)
        # Use simple selection mode since we use checkboxes for logic
        self.content_tree.setSelectionMode(QTreeWidget.SelectionMode.SingleSelection)
        self.content_tree.itemChanged.connect(self.on_tree_item_changed)
        self.content_tree.itemExpanded.connect(self.on_item_expanded)
        right_layout.addWidget(self.content_tree)
        
        # Action Bar
        action_layout = QHBoxLayout()
        
        # Reset Button
        self.reset_btn = QPushButton(" Reset")
        self.reset_btn.setIcon(qta.icon('fa5s.trash-alt', color='#e74c3c'))
        self.reset_btn.clicked.connect(self.reset_selection)
        self.reset_btn.setEnabled(False) # Enabled only when items selected

        # Main Download Button
        self.download_btn = QPushButton(" Download Selected (0)")
        self.download_btn.setIcon(qta.icon('fa5s.cloud-download-alt'))
        self.download_btn.clicked.connect(self.start_batch_download)
        self.download_btn.setEnabled(False)
        self.download_btn.setStyleSheet("text-align: left; padding: 5px;")
        
        action_layout.addStretch()
        action_layout.addWidget(self.reset_btn)
        action_layout.addWidget(self.download_btn)
        right_layout.addLayout(action_layout)

        self.splitter.addWidget(right_panel)
        self.splitter.setStretchFactor(0, 1)
        self.splitter.setStretchFactor(1, 3)

        main_layout.addWidget(self.splitter, 1)

        # 3. Log Drawer
        self.log_container = QWidget()
        log_layout = QVBoxLayout(self.log_container)
        log_layout.setContentsMargins(0, 5, 0, 0)
        
        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setFont(QFont("Menlo", 11))
        self.log_text.setMaximumHeight(150)
        log_layout.addWidget(self.log_text)
        
        self.log_container.setVisible(False)
        main_layout.addWidget(self.log_container)

        # 4. Status Bar
        status_layout = QHBoxLayout()
        
        self.status_label = QLabel("Ready")
        self.progress_bar = QProgressBar()
        self.progress_bar.setFixedWidth(200)
        self.progress_bar.setTextVisible(False)
        
        self.cancel_btn = QPushButton()
        self.cancel_btn.setIcon(qta.icon('fa5s.stop-circle', color='#e74c3c'))
        self.cancel_btn.setToolTip("Cancel Operation")
        self.cancel_btn.clicked.connect(self.cancel_download)
        self.cancel_btn.setVisible(False)

        self.toggle_log_btn = QPushButton()
        self.toggle_log_btn.setIcon(qta.icon('fa5s.terminal'))
        self.toggle_log_btn.setCheckable(True)
        self.toggle_log_btn.setToolTip("Toggle Logs")
        self.toggle_log_btn.toggled.connect(self.toggle_logs)
        self.toggle_log_btn.setFlat(True)

        status_layout.addWidget(self.status_label)
        status_layout.addWidget(self.cancel_btn)
        status_layout.addStretch()
        status_layout.addWidget(self.progress_bar)
        status_layout.addWidget(self.toggle_log_btn)

        main_layout.addLayout(status_layout)

    # --- UI Logic ---

    def toggle_logs(self, checked):
        self.log_container.setVisible(checked)
        if checked:
            self.log_text.verticalScrollBar().setValue(
                self.log_text.verticalScrollBar().maximum()
            )

    def log(self, message: str):
        self.log_text.append(message)
        sb = self.log_text.verticalScrollBar()
        if sb.value() == sb.maximum():
            sb.setValue(sb.maximum())
        
        if "Phase" in message or "Downloading" in message or "Error" in message:
             self.status_label.setText(message)

    def load_courses(self):
        if not os.path.exists(downloader.CACHE_FILE) and not self.auto_refresh_attempted:
            self.auto_refresh_attempted = True
            self.log("⚠️ Cache missing. Auto-refreshing cookies...")
            QTimer.singleShot(100, self.refresh_cookies)
            return

        try:
            courses = downloader.list_available_courses()
            self.course_list.clear()
            
            if courses:
                for course in courses:
                    item = self.course_list.addItem(course)
                self.status_label.setText(f"Loaded {len(courses)} courses.")
            else:
                self.status_label.setText("No courses found. Please Refresh Cookies.")
                
        except Exception as e:
            self.log(f"❌ Error loading courses: {e}")

    def on_course_selected(self, current, previous):
        if not current:
            self.content_tree.clear()
            self.course_title_label.setText("Select a Course")
            return

        course_code = current.text()
        self.course_title_label.setText(course_code)
        
        # Populate Tree
        try:
            # Block signals to prevent 'itemChanged' from firing during population
            self.content_tree.blockSignals(True)
            self.content_tree.clear()
            
            folders = downloader.get_course_folders(course_code)
            
            # Check if we have selections for this course
            course_selections = self.global_selection.get(course_code, {})
            
            if folders:
                for title, url in folders:
                    item = QTreeWidgetItem(self.content_tree)
                    item.setText(0, title)
                    item.setText(1, "Folder")
                    item.setIcon(0, qta.icon('fa5s.folder', color='#f1c40f'))
                    item.setData(0, Qt.ItemDataRole.UserRole, url)
                    item.setData(0, Qt.ItemDataRole.UserRole + 1, "folder") # Store type
                    
                    # Add Checkbox
                    item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                    
                    # Restore check state
                    if url in course_selections:
                        item.setCheckState(0, Qt.CheckState.Checked)
                    else:
                        item.setCheckState(0, Qt.CheckState.Unchecked)
                    
                    # Add Dummy Child for Lazy Loading
                    dummy = QTreeWidgetItem()
                    item.addChild(dummy)

                self.status_label.setText(f"Found {len(folders)} folders.")
            else:
                self.status_label.setText("No folders found.")
            
            self.content_tree.blockSignals(False)

        except Exception as e:
            self.log(f"❌ Error loading folders: {e}")

    def on_item_expanded(self, item):
        """Handle Lazy Loading"""
        # Check if item has a dummy child (child count 1, empty text)
        if item.childCount() == 1 and not item.child(0).text(0):
            course_code = self.course_list.currentItem().text()
            url = item.data(0, Qt.ItemDataRole.UserRole)
            
            # Indicate Loading
            item.child(0).setText(0, "Loading...")
            
            # Fetch Content
            self.fetcher_thread = ContentFetcherThread(course_code, url, item)
            self.fetcher_thread.content_ready.connect(self.on_content_fetched)
            self.fetcher_thread.start()

    def on_content_fetched(self, items, parent_item):
        """Populate tree with fetched items"""
        # Remove dummy
        parent_item.takeChildren()
        
        # Get course selections to restore checkboxes
        course_code = self.course_list.currentItem().text()
        course_selections = self.global_selection.get(course_code, {})
        
        if not items:
            # Empty folder
            empty = QTreeWidgetItem(parent_item)
            empty.setText(0, "(Empty)")
            empty.setDisabled(True)
            return

        # Disable signal blocking for a moment might be needed if we want events
        # But usually blocking signals on tree is for the whole tree
        self.content_tree.blockSignals(True)

        for content in items:
            child = QTreeWidgetItem(parent_item)
            child.setText(0, content['title'])
            child.setData(0, Qt.ItemDataRole.UserRole, content['url'])
            
            item_type = content['type'] if content['type'] == 'folder' else 'file'
            child.setData(0, Qt.ItemDataRole.UserRole + 1, item_type)
            
            # Common: Checkbox
            child.setFlags(child.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            if content['url'] in course_selections:
                child.setCheckState(0, Qt.CheckState.Checked)
            else:
                child.setCheckState(0, Qt.CheckState.Unchecked)

            if item_type == 'folder':
                child.setText(1, "Folder")
                child.setIcon(0, qta.icon('fa5s.folder', color='#f1c40f'))
                # Add dummy for recursion
                child.addChild(QTreeWidgetItem())
            else: # file or attachment
                child.setText(1, "File")
                child.setIcon(0, qta.icon('fa5s.file-alt', color='#3498db'))
        
        self.content_tree.blockSignals(False)


    def on_tree_item_changed(self, item, column):
        """Handle Checkbox Toggle"""
        current_course = self.course_list.currentItem()
        if not current_course: return
        
        # Check if item is user checkable
        if not (item.flags() & Qt.ItemFlag.ItemIsUserCheckable):
            return

        course_code = current_course.text()
        url = item.data(0, Qt.ItemDataRole.UserRole)
        item_type = item.data(0, Qt.ItemDataRole.UserRole + 1)
        title = item.text(0)
        
        # Calculate path relative to root
        path_parts = []
        parent = item.parent()
        while parent:
            path_parts.insert(0, parent.text(0))
            parent = parent.parent()
        relative_path = os.path.join(*path_parts) if path_parts else ""
        
        # Initialize course dict if needed
        if course_code not in self.global_selection:
            self.global_selection[course_code] = {}
            
        if item.checkState(0) == Qt.CheckState.Checked:
            # Add to selection
            self.global_selection[course_code][url] = {
                'title': title,
                'type': item_type,
                'path': relative_path
            }
        else:
            # Remove from selection
            if url in self.global_selection[course_code]:
                del self.global_selection[course_code][url]
                
            # Cleanup empty courses
            if not self.global_selection[course_code]:
                del self.global_selection[course_code]
                
        self.update_download_button()

    def update_download_button(self):
        total_items = sum(len(items) for items in self.global_selection.values())
        self.download_btn.setText(f" Download Selected ({total_items})")
        self.download_btn.setEnabled(total_items > 0)
        self.reset_btn.setEnabled(total_items > 0)

    def reset_selection(self):
        """Clear all selections across all courses"""
        if not self.global_selection:
            return
            
        reply = QMessageBox.question(
            self, 
            "Reset Selection", 
            "Are you sure you want to clear all selected items?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        
        if reply == QMessageBox.StandardButton.Yes:
            self.global_selection.clear()
            self.update_download_button()
            
            # Refresh current view to uncheck items
            current = self.course_list.currentItem()
            if current:
                self.on_course_selected(current, None)
                
            self.status_label.setText("Selection cleared.")

    # --- Actions ---

    def refresh_cookies(self):
        if not os.getenv('NETID') or not os.getenv('NETPASSWORD'):
            reply = QMessageBox.question(self, "Setup Required", "NetID/Password not set. Configure now?")
            if reply == QMessageBox.StandardButton.Yes:
                self.show_settings()
            return

        if self.cookie_thread and self.cookie_thread.isRunning():
            return

        self.log("🔄 Refreshing Cookies...")
        self.cancel_btn.setVisible(False)
        self.progress_bar.setValue(0)
        
        self.cookie_thread = CookieFetcherThread()
        self.cookie_thread.progress_update.connect(self.update_progress)
        self.cookie_thread.log_message.connect(self.log)
        self.cookie_thread.operation_complete.connect(self.on_cookie_complete)
        self.cookie_thread.start()

    def on_cookie_complete(self, success, message):
        if success:
            QTimer.singleShot(0, self.load_courses)
            QMessageBox.information(self, "成功", message)
        else:
            # 更友善的錯誤訊息框
            error_box = QMessageBox(self)
            error_box.setIcon(QMessageBox.Icon.Warning)
            error_box.setWindowTitle("Cookie 刷新失敗")
            error_box.setText("無法完成 Cookie 刷新")
            error_box.setInformativeText("建議稍後再試一次，或檢查設定是否正確。")
            error_box.setDetailedText(message)
            error_box.setStandardButtons(QMessageBox.StandardButton.Retry | QMessageBox.StandardButton.Close)
            error_box.setDefaultButton(QMessageBox.StandardButton.Retry)

            result = error_box.exec()
            if result == QMessageBox.StandardButton.Retry:
                # 使用者點擊重試
                QTimer.singleShot(500, self.refresh_cookies)

        self.progress_bar.setValue(0)
        self.status_label.setText("Ready")

    def start_batch_download(self):
        if not self.global_selection:
            return

        # Prepare tasks dictionary: {course: {url: {...}}}
        tasks = self.global_selection
            
        if self.downloader_thread and self.downloader_thread.isRunning():
            return

        self.log(f"📥 Starting Batch Download...")
        self.cancel_btn.setVisible(True)
        self.progress_bar.setValue(0)

        self.downloader_thread = DownloaderThread(tasks)
        self.downloader_thread.progress_update.connect(self.update_progress)
        self.downloader_thread.log_message.connect(self.log)
        self.downloader_thread.operation_complete.connect(self.on_download_complete)
        self.downloader_thread.start()

    def cancel_download(self):
        if self.downloader_thread and self.downloader_thread.isRunning():
            reply = QMessageBox.question(self, "Confirm", "Stop downloading?", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            if reply == QMessageBox.StandardButton.Yes:
                self.downloader_thread.stop()
                self.log("⚠️ Stopping...")
                self.cancel_btn.setEnabled(False)

    def update_progress(self, val, msg):
        self.progress_bar.setValue(val)
        self.status_label.setText(msg)

    def on_download_complete(self, success, message):
        self.cancel_btn.setVisible(False)
        self.cancel_btn.setEnabled(True)
        self.progress_bar.setValue(0)
        self.status_label.setText(message if success else "Failed")

        if success:
            QMessageBox.information(self, "完成", message)
            # Optional: Clear selection after success?
            # self.global_selection.clear()
            # self.update_download_button()
            # self.on_course_selected(self.course_list.currentItem(), None) # Refresh view
        else:
            if "Cancelled" not in message and "取消" not in message:
                # 更友善的錯誤訊息框
                error_box = QMessageBox(self)
                error_box.setIcon(QMessageBox.Icon.Warning)
                error_box.setWindowTitle("下載失敗")
                error_box.setText("部分或全部檔案下載失敗")
                error_box.setInformativeText("建議稍後再試一次。如果問題持續，請檢查網路連線或嘗試刷新 Cookie。")
                error_box.setDetailedText(message)
                error_box.setStandardButtons(QMessageBox.StandardButton.Retry | QMessageBox.StandardButton.Close)
                error_box.setDefaultButton(QMessageBox.StandardButton.Retry)

                result = error_box.exec()
                if result == QMessageBox.StandardButton.Retry:
                    # 使用者點擊重試
                    QTimer.singleShot(500, self.start_batch_download)
            else:
                # 使用者主動取消
                self.status_label.setText("已取消")

    def check_required_settings(self):
        """Check if required settings are present, prompt user if not"""
        blackboard_url = os.getenv('BLACKBOARD_URL', '').strip()
        netid = os.getenv('NETID', '').strip()
        password = os.getenv('NETPASSWORD', '').strip()

        if not blackboard_url or not netid or not password:
            missing = []
            if not blackboard_url:
                missing.append("Blackboard URL")
            if not netid:
                missing.append("NetID")
            if not password:
                missing.append("Password")

            msg = f"Missing required settings: {', '.join(missing)}\n\nPlease configure them now to use the application."

            QMessageBox.warning(self, "Setup Required", msg)

            # Open settings dialog
            dlg = SettingsDialog(self)
            if dlg.exec() == QDialog.DialogCode.Accepted:
                # Settings saved, reload and continue
                self.init_theme()
                self.load_courses()
            else:
                # User cancelled, show message and don't load courses
                self.status_label.setText("Setup required. Click Settings to configure.")
        else:
            # All settings present, load courses normally
            self.load_courses()

    def show_settings(self):
        dlg = SettingsDialog(self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.init_theme()

def main():
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()