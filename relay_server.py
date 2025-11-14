#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Relay Server - Trung gian kết nối giữa Admin Dashboard và các PC clients
Giải quyết vấn đề NAT/Firewall khi các PC ở khác mạng
"""

import os
import json
import time
import threading
import webbrowser
from flask import Flask, render_template_string, jsonify, request
from flask_cors import CORS
from flask_socketio import SocketIO, emit, join_room
from datetime import datetime

# Supabase integration (optional)
try:
    from supabase_integration import SupabaseStorage
    SUPABASE_AVAILABLE = True
except ImportError:
    SUPABASE_AVAILABLE = False
    print("[RelayServer] ⚠️ Supabase not available. Install: pip install supabase")

# HTML Template cho Relay Server Admin Dashboard
RELAY_ADMIN_HTML = """
<!DOCTYPE html>
<html lang="vi">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Relay Server - PC Management</title>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        
        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: #1e1e1e;
            color: #ffffff;
            padding: 20px;
        }
        
        .header {
            background: #252526;
            padding: 20px;
            border-radius: 8px;
            margin-bottom: 20px;
        }
        
        .header h1 {
            color: #4CAF50;
            font-size: 28px;
            margin-bottom: 10px;
        }
        
        .stats {
            display: flex;
            gap: 20px;
            margin-bottom: 20px;
        }
        
        .stat-card {
            background: #252526;
            padding: 15px;
            border-radius: 8px;
            flex: 1;
            min-width: 150px;
        }
        
        .stat-label {
            color: #888;
            font-size: 12px;
            margin-bottom: 5px;
        }
        
        .stat-value {
            font-size: 32px;
            font-weight: bold;
            color: #4CAF50;
        }
        
        .pc-grid {
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(400px, 1fr));
            gap: 20px;
        }
        
        .pc-card {
            background: #252526;
            border: 2px solid #3e3e42;
            border-radius: 8px;
            padding: 15px;
            transition: transform 0.2s, box-shadow 0.2s;
        }
        
        .pc-card.online {
            border-color: #4CAF50;
        }
        
        .pc-card.offline {
            border-color: #f44336;
            opacity: 0.7;
        }
        
        .pc-screenshot {
            width: 100%;
            height: 300px;
            background: #000;
            border-radius: 4px;
            margin-bottom: 10px;
            display: flex;
            align-items: center;
            justify-content: center;
            overflow: hidden;
            position: relative;
            cursor: crosshair;
        }
        
        .pc-screenshot img {
            max-width: 100%;
            max-height: 100%;
            object-fit: contain;
            user-select: none;
            transition: opacity 0.2s ease;
            opacity: 1;
        }
        
        
        .pc-screenshot.controlling {
            border: 3px solid #4CAF50;
        }
        
        .screenshot-maximize-btn {
            position: absolute;
            top: 5px;
            right: 5px;
            background: rgba(0, 0, 0, 0.7);
            color: white;
            border: none;
            padding: 5px 10px;
            border-radius: 4px;
            cursor: pointer;
            font-size: 12px;
            z-index: 10;
            opacity: 0;
            transition: opacity 0.3s;
        }
        
        .pc-screenshot:hover .screenshot-maximize-btn {
            opacity: 1;
        }
        
        .screenshot-maximize-btn:hover {
            background: rgba(0, 0, 0, 0.9);
        }
        
        /* Fullscreen Modal */
        .screenshot-modal {
            display: none;
            position: fixed;
            top: 0;
            left: 0;
            width: 100%;
            height: 100%;
            background: rgba(0, 0, 0, 0.95);
            z-index: 9999;
            cursor: crosshair;
        }
        
        .screenshot-modal.active {
            display: flex;
            align-items: center;
            justify-content: center;
        }
        
        .screenshot-modal-content {
            position: relative;
            width: 100%;
            height: 100%;
            display: flex;
            align-items: center;
            justify-content: center;
            padding: 20px;
        }
        
        .screenshot-modal img {
            max-width: 100%;
            max-height: 100%;
            object-fit: contain;
            user-select: none;
        }
        
        .screenshot-modal-close {
            position: absolute;
            top: 20px;
            right: 20px;
            background: rgba(255, 0, 0, 0.8);
            color: white;
            border: none;
            padding: 10px 20px;
            border-radius: 4px;
            cursor: pointer;
            font-size: 16px;
            font-weight: bold;
            z-index: 10000;
        }
        
        .screenshot-modal-close:hover {
            background: rgba(255, 0, 0, 1);
        }
        
        .screenshot-modal-info {
            position: absolute;
            top: 20px;
            left: 20px;
            background: rgba(0, 0, 0, 0.7);
            color: white;
            padding: 10px 15px;
            border-radius: 4px;
            font-size: 14px;
            z-index: 10000;
        }
        
        .control-panel {
            background: #252526;
            padding: 15px;
            border-radius: 8px;
            margin-top: 10px;
            display: none;
        }
        
        .control-panel.active {
            display: block;
        }
        
        .control-buttons {
            display: flex;
            gap: 10px;
            margin-bottom: 10px;
            flex-wrap: wrap;
        }
        
        .control-buttons button {
            flex: 1;
            min-width: 100px;
        }
        
        .keyboard-input {
            width: 100%;
            padding: 8px;
            background: #1e1e1e;
            border: 1px solid #3e3e42;
            border-radius: 4px;
            color: white;
            font-size: 14px;
            margin-bottom: 10px;
        }
        
        .control-info {
            font-size: 11px;
            color: #888;
            margin-top: 10px;
        }
        
        button {
            background: #0e639c;
            color: white;
            border: none;
            padding: 8px 16px;
            border-radius: 4px;
            cursor: pointer;
            font-size: 12px;
            transition: background 0.3s;
        }
        
        button:hover {
            background: #1177bb;
        }
        
        .refresh-controls {
            display: flex;
            align-items: center;
            gap: 10px;
            margin-top: 10px;
        }
        
        .refresh-controls label {
            color: #888;
            font-size: 12px;
        }
        
        .refresh-controls select {
            background: #1e1e1e;
            color: white;
            border: 1px solid #3e3e42;
            border-radius: 4px;
            padding: 5px 10px;
            font-size: 12px;
            cursor: pointer;
        }
        
        .refresh-controls select:hover {
            border-color: #4e4e52;
        }
        
        .refresh-controls select:focus {
            outline: none;
            border-color: #0e639c;
        }
        
        .url-display {
            display: flex;
            align-items: center;
            margin-bottom: 10px;
            padding: 8px;
            background: rgba(0, 0, 0, 0.3);
            border-radius: 4px;
        }
        
        .url-display label {
            color: #888;
            font-size: 12px;
            margin-right: 5px;
        }
        
        .realtime-indicator {
            display: inline-block;
            width: 8px;
            height: 8px;
            border-radius: 50%;
            background: #4CAF50;
            margin-left: 5px;
            animation: pulse 1s infinite;
        }
        
        @keyframes pulse {
            0%, 100% { opacity: 1; }
            50% { opacity: 0.5; }
        }
    </style>
</head>
<body>
    <div class="header">
        <h1>🔄 Relay Server - PC Management</h1>
        <div class="url-display">
            <label>Public URL:</label>
            <span id="public-url-display" style="color: #4CAF50; font-weight: bold; font-family: monospace; margin-left: 10px;">Loading...</span>
            <button onclick="copyPublicUrl()" style="margin-left: 10px; padding: 4px 8px; font-size: 11px;">📋 Copy</button>
        </div>
        <div class="header-buttons" style="display: flex; gap: 10px; margin-top: 10px; flex-wrap: wrap;">
            <button onclick="refreshAll()">🔄 Refresh All</button>
            <button onclick="openRemoteControlDashboard()" style="background: #4CAF50;">
                🖥️ Remote Control Dashboard
            </button>
            <button onclick="window.open('/remote', '_blank')" style="background: #9C27B0;">
                🎮 Remote Dashboard (via Relay)
            </button>
        </div>
        <div class="refresh-controls">
            <label>Refresh Rate:</label>
            <select id="refresh-rate-select" onchange="changeRefreshRate()">
                <option value="30">Ultra Fast (30ms)</option>
                <option value="50" selected>Ultra Fast (50ms)</option>
                <option value="100">Very Fast (100ms)</option>
                <option value="200">Realtime (200ms)</option>
                <option value="500">Fast (500ms)</option>
                <option value="1000">Normal (1s)</option>
                <option value="2000">Slow (2s)</option>
                <option value="5000">Very Slow (5s)</option>
                <option value="10000">Manual (10s)</option>
                <option value="0">Manual Only</option>
            </select>
            <span id="refresh-status"></span>
        </div>
    </div>
    
    <div class="stats">
        <div class="stat-card">
            <div class="stat-label">Total PCs</div>
            <div class="stat-value" id="stat-total">0</div>
        </div>
        <div class="stat-card">
            <div class="stat-label">Online</div>
            <div class="stat-value" id="stat-online">0</div>
        </div>
    </div>
    
    <div id="pc-container" class="pc-grid"></div>
    
    <!-- Fullscreen Screenshot Modal -->
    <div id="screenshot-modal" class="screenshot-modal">
        <div class="screenshot-modal-content" id="screenshot-modal-content">
            <button class="screenshot-modal-close" onclick="closeMaximizeScreenshot()">✕ Đóng (ESC)</button>
            <div class="screenshot-modal-info" id="screenshot-modal-info"></div>
            <img id="screenshot-modal-img" src="" alt="Fullscreen Screenshot">
        </div>
    </div>
    
    <script src="https://cdn.socket.io/4.5.4/socket.io.min.js"></script>
    <script>
        // WebSocket connection cho realtime updates
        let socket = null;
        let useWebSocket = true;
        
        // Connect WebSocket
        function connectWebSocket() {
            try {
                socket = io();
                
                socket.on('connect', () => {
                    console.log('[WebSocket] ✅ Connected to Relay Server');
                    // Join admin room để nhận updates
                    socket.emit('admin_join');
                });
                
                socket.on('disconnect', () => {
                    console.log('[WebSocket] ❌ Disconnected');
                    // Tự động reconnect sau 2 giây
                    setTimeout(connectWebSocket, 2000);
                });
                
                socket.on('connected', (data) => {
                    console.log('[WebSocket]', data.message);
                });
                
                socket.on('admin_joined', (data) => {
                    console.log('[WebSocket]', data.message);
                });
                
                // Nhận PC update realtime
                socket.on('pc_update', (data) => {
                    console.log('[WebSocket] PC update:', data);
                    // Refresh UI ngay lập tức
                    refreshAll();
                });
                
                // Nhận screenshot update realtime qua WebSocket - KHÔNG dùng HTTP
                socket.on('screenshot_update', (data) => {
                    console.log('[WebSocket] Screenshot update:', data);
                    // Update screenshot trực tiếp từ WebSocket, không dùng HTTP GET
                    const pcId = data.pc_id;
                    const screenshotUrl = data.screenshot_url;
                    if (pcId && screenshotUrl) {
                        const imgEl = document.querySelector(`#screenshot-${pcId} img`);
                        if (imgEl) {
                            // Update trực tiếp từ WebSocket URL - không cần HTTP GET
                            imgEl.src = screenshotUrl + '?t=' + Date.now();
                            imgEl.style.opacity = '1';
                            screenshotLastSuccess[pcId] = imgEl.src;
                            screenshotRetryCount[pcId] = 0;
                            // Tắt HTTP polling cho PC này khi WebSocket connected
                            if (screenshotRefreshIntervals[pcId]) {
                                clearInterval(screenshotRefreshIntervals[pcId]);
                                delete screenshotRefreshIntervals[pcId];
                            }
                        }
                    }
                });
                
                // Nhận instances update realtime
                socket.on('instances_update', (data) => {
                    console.log('[WebSocket] Instances update:', data);
                    // Refresh UI để update instances
                    refreshAll();
                });
                
                // Nhận instance screenshot update realtime
                socket.on('instance_screenshot_update', (data) => {
                    console.log('[WebSocket] Instance screenshot update:', data);
                    // Có thể refresh nếu cần
                });
                
            } catch (e) {
                console.error('[WebSocket] Connection error:', e);
                useWebSocket = false;
            }
        }
        
        // Connect WebSocket khi page load
        if (useWebSocket && typeof io !== 'undefined') {
            connectWebSocket();
        } else {
            console.warn('[WebSocket] Socket.IO not available, using HTTP polling only');
        }
        
        function refreshAll() {
            fetch('/api/pcs')
                .then(res => res.json())
                .then(data => {
                    updateUI(data);
                });
        }
        
        let refreshInterval = null;
        let currentRefreshRate = 1000; // Default 1s
        
        function changeRefreshRate() {
            const select = document.getElementById('refresh-rate-select');
            const rate = parseInt(select.value);
            currentRefreshRate = rate;
            
            // Lưu preference vào localStorage
            localStorage.setItem('relay_refresh_rate', rate);
            
            // Gửi refresh rate đến server để broadcast đến tất cả clients
            if (socket && socket.connected) {
                socket.emit('set_refresh_rate', { rate: rate });
            } else {
                // Fallback: HTTP API
                fetch('/api/set-refresh-rate', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({rate: rate})
                });
            }
            
            // Clear tất cả intervals cũ
            if (refreshInterval) {
                clearInterval(refreshInterval);
                refreshInterval = null;
            }
            
            // Clear tất cả screenshot intervals
            Object.values(screenshotRefreshIntervals).forEach(interval => {
                if (interval) clearInterval(interval);
            });
            Object.keys(screenshotRefreshIntervals).forEach(key => {
                delete screenshotRefreshIntervals[key];
            });
            
            // Update status
            const statusEl = document.getElementById('refresh-status');
            if (rate === 0) {
                statusEl.textContent = 'Manual Only';
                statusEl.innerHTML = '';
            } else if (rate <= 200) {
                statusEl.innerHTML = '<span class="realtime-indicator"></span> Realtime';
            } else {
                statusEl.textContent = `Auto (${rate}ms)`;
                statusEl.innerHTML = '';
            }
            
            // Start new interval nếu không phải manual
            if (rate > 0) {
                refreshInterval = setInterval(refreshAll, rate);
            }
            
            // Re-setup screenshot auto refresh cho tất cả PCs online
            const pcCards = document.querySelectorAll('.pc-card.online');
            pcCards.forEach(card => {
                const pcId = card.querySelector('.pc-screenshot')?.getAttribute('data-pc-id');
                if (pcId) {
                    setupScreenshotAutoRefresh(pcId);
                }
            });
        }
        
        // URL Monitor
        let currentPublicUrl = null;
        let urlCheckInterval = null;
        
        function updatePublicUrlDisplay() {
            fetch('/api/webhook/get-url')
                .then(res => res.json())
                .then(data => {
                    if (data.success && data.url) {
                        const urlDisplay = document.getElementById('public-url-display');
                        if (urlDisplay) {
                            const newUrl = data.url;
                            if (newUrl !== currentPublicUrl) {
                                currentPublicUrl = newUrl;
                                urlDisplay.textContent = newUrl;
                                urlDisplay.style.color = '#4CAF50';
                                
                                // Flash effect khi URL thay đổi
                                urlDisplay.style.animation = 'none';
                                setTimeout(() => {
                                    urlDisplay.style.animation = 'pulse 0.5s ease-in-out 3';
                                }, 10);
                                
                                console.log(`[URL] Updated: ${newUrl}`);
                            }
                        }
                    } else {
                        const urlDisplay = document.getElementById('public-url-display');
                        if (urlDisplay) {
                            urlDisplay.textContent = 'Not available';
                            urlDisplay.style.color = '#ff6b6b';
                        }
                    }
                })
                .catch(err => {
                    const urlDisplay = document.getElementById('public-url-display');
                    if (urlDisplay) {
                        urlDisplay.textContent = 'Error loading URL';
                        urlDisplay.style.color = '#ff6b6b';
                    }
                });
        }
        
        function copyPublicUrl() {
            if (currentPublicUrl) {
                navigator.clipboard.writeText(currentPublicUrl).then(() => {
                    const btn = event.target;
                    const originalText = btn.textContent;
                    btn.textContent = '✅ Copied!';
                    setTimeout(() => {
                        btn.textContent = originalText;
                    }, 2000);
                }).catch(err => {
                    alert('Failed to copy URL');
                });
            }
        }
        
        function openRemoteControlDashboard() {
            // Mở Remote Control Dashboard trực tiếp (localhost:8080)
            const remoteUrl = 'http://localhost:8080/';
            window.open(remoteUrl, '_blank');
        }
        
        function startUrlMonitor() {
            // Load URL ngay lập tức
            updatePublicUrlDisplay();
            
            // Check URL mỗi 3 giây
            if (urlCheckInterval) {
                clearInterval(urlCheckInterval);
            }
            urlCheckInterval = setInterval(updatePublicUrlDisplay, 3000);
        }
        
        // Load saved preference
        window.addEventListener('DOMContentLoaded', () => {
            const savedRate = localStorage.getItem('relay_refresh_rate');
            if (savedRate) {
                const select = document.getElementById('refresh-rate-select');
                select.value = savedRate;
                changeRefreshRate();
            } else {
                // Default: start với 1s
                changeRefreshRate();
            }
            
            // Start URL monitor
            startUrlMonitor();
        });
        
        // Cache để tránh tạo lại HTML mỗi lần
        const pcCardCache = new Map();
        
        function updateUI(data) {
            document.getElementById('stat-total').textContent = data.stats.total || 0;
            document.getElementById('stat-online').textContent = data.stats.online || 0;
            
            const container = document.getElementById('pc-container');
            const currentTime = Date.now();
            
            // Tạo map PC ID -> PC data (lưu global để dùng cho maximize)
            pcMap = new Map();
            data.pcs.forEach(pc => {
                pcMap.set(pc.id, pc);
            });
            
            // Update hoặc tạo mới cards - chỉ update thay đổi, không tạo lại toàn bộ
            data.pcs.forEach(pc => {
                let card = document.getElementById(`pc-card-${pc.id}`);
                
                if (!card) {
                    // Tạo mới card
                    card = document.createElement('div');
                    card.id = `pc-card-${pc.id}`;
                    card.className = `pc-card ${pc.status}`;
                    
                    card.innerHTML = `
                        <h3>${pc.name}</h3>
                        <div class="pc-screenshot" id="screenshot-${pc.id}" data-pc-id="${pc.id}">
                            <img id="img-${pc.id}" src="/api/pc/${pc.id}/screenshot?t=${currentTime}" alt="${pc.name}" 
                                 style="display: block; width: 100%; height: 100%; object-fit: contain; opacity: 1;"
                                 onload="handleImageLoad('${pc.id}', this)"
                                 onerror="handleImageError('${pc.id}', this)">
                            <button class="screenshot-maximize-btn" onclick="maximizeScreenshot('${pc.id}')" title="Maximize để điều khiển dễ hơn">
                                🔍 Maximize
                            </button>
                        </div>
                        <p id="info-${pc.id}">Instances: ${pc.instances_count || 0} | Online: ${pc.instances_online || 0}</p>
                        <div style="display: flex; gap: 10px; margin-top: 10px; flex-wrap: wrap;">
                            <button onclick="openPCRemoteDashboard('${pc.id}')" style="background: #9C27B0; flex: 1;" ${pc.status === 'offline' ? 'disabled' : ''}>
                                🖥️ Remote Dashboard
                            </button>
                            <button onclick="toggleControl('${pc.id}')" style="background: #0e639c; flex: 1;" ${pc.status === 'offline' ? 'disabled' : ''}>
                                🎮 Hiện Điều Khiển
                            </button>
                        </div>
                        <div class="control-panel" id="control-${pc.id}">
                            <div class="control-buttons">
                                <button onclick="sendCommand('${pc.id}', 'show_ui', {show: true})">🖥️ Show UI</button>
                                <button onclick="sendCommand('${pc.id}', 'show_ui', {show: false})">🙈 Hide UI</button>
                            </div>
                            <input type="text" class="keyboard-input" id="keyboard-${pc.id}" 
                                   placeholder="Nhập text và nhấn Enter để gửi..." 
                                   onkeypress="if(event.key==='Enter') sendKeyboard('${pc.id}')">
                            <div class="control-info">
                                Click vào screenshot để điều khiển chuột | Scroll để cuộn | Double-click để double-click
                            </div>
                        </div>
                    `;
                    
                    container.appendChild(card);
                    
                    // Setup mouse controls cho PC mới
                    if (pc.status === 'online') {
                        setupMouseControls(pc.id);
                        setupScreenshotAutoRefresh(pc.id);
                    }
                } else {
                    // Update existing card - chỉ update thay đổi
                    const nameEl = card.querySelector('h3');
                    const infoEl = document.getElementById(`info-${pc.id}`);
                    const imgEl = document.getElementById(`img-${pc.id}`);
                    
                    if (nameEl) nameEl.textContent = pc.name;
                    if (infoEl) infoEl.textContent = `Instances: ${pc.instances_count || 0} | Online: ${pc.instances_online || 0}`;
                    
                    // Update card class
                    card.className = `pc-card ${pc.status}`;
                    
                    // Không update screenshot src ngay - để loadScreenshotWithRetry xử lý
                    // Chỉ setup auto refresh nếu chưa có
                    if (pc.status === 'online' && !screenshotRefreshIntervals[pc.id]) {
                        setupScreenshotAutoRefresh(pc.id);
                    }
                }
            });
            
            // Remove cards không còn tồn tại
            const existingCards = container.querySelectorAll('.pc-card');
            existingCards.forEach(card => {
                const pcId = card.id.replace('pc-card-', '');
                if (!pcMap.has(pcId)) {
                    // Clear intervals trước khi remove
                    if (screenshotRefreshIntervals[pcId]) {
                        clearInterval(screenshotRefreshIntervals[pcId]);
                        delete screenshotRefreshIntervals[pcId];
                    }
                    card.remove();
                }
            });
        }
        
        // Timeout để ẩn loading nếu quá lâu (5 giây) - phải khai báo trước các hàm sử dụng
        const loadingTimeouts = {};
        
        function handleImageLoad(pcId, imgEl) {
            // Image load thành công - hiển thị hình
            // Lưu URL thành công để giữ lại khi có lỗi
            const currentSrc = imgEl.src;
            screenshotLastSuccess[pcId] = currentSrc;
            screenshotRetryCount[pcId] = 0; // Reset retry count
            
            // Đảm bảo opacity = 1 để hiển thị
            imgEl.style.opacity = '1';
            
            // Clear loading timeout
            if (loadingTimeouts[pcId]) {
                clearTimeout(loadingTimeouts[pcId]);
                delete loadingTimeouts[pcId];
            }
        }
        
        function handleImageError(pcId, imgEl) {
            // Retry load image - giữ hình cũ cho đến khi có hình mới
            if (!screenshotRetryCount[pcId]) {
                screenshotRetryCount[pcId] = 0;
            }
            
            // Quan trọng: Giữ hình cũ nếu có - không để màn hình đen
            if (screenshotLastSuccess[pcId]) {
                // Quay lại hình cũ ngay lập tức
                if (imgEl.src !== screenshotLastSuccess[pcId]) {
                    imgEl.src = screenshotLastSuccess[pcId];
                }
                imgEl.style.opacity = '1'; // Đảm bảo hiển thị hình cũ
            }
            
            if (screenshotRetryCount[pcId] < MAX_RETRY) {
                screenshotRetryCount[pcId]++;
                // Retry sau 200ms - giữ hình cũ trong lúc chờ
                setTimeout(() => {
                    if (imgEl && imgEl.parentElement) {
                        // Pre-load hình mới trước khi update
                        const newUrl = `/api/pc/${pcId}/screenshot?t=${Date.now()}`;
                        const testImg = new Image();
                        
                        testImg.onload = function() {
                            // Chỉ update khi load thành công - giữ hình cũ cho đến lúc này
                            if (imgEl && imgEl.parentElement) {
                                imgEl.src = newUrl;
                                imgEl.style.opacity = '1';
                                screenshotLastSuccess[pcId] = newUrl; // Lưu hình mới
                            }
                        };
                        
                        testImg.onerror = function() {
                            // Giữ hình cũ nếu load fail
                            if (screenshotLastSuccess[pcId] && imgEl) {
                                if (imgEl.src !== screenshotLastSuccess[pcId]) {
                                    imgEl.src = screenshotLastSuccess[pcId];
                                }
                                imgEl.style.opacity = '1';
                            }
                        };
                        
                        // Bắt đầu load - hình cũ vẫn hiển thị
                        testImg.src = newUrl;
                    }
                }, 200);
            } else {
                // Đã retry hết - giữ hình cũ, không làm gì
                if (screenshotLastSuccess[pcId] && imgEl) {
                    if (imgEl.src !== screenshotLastSuccess[pcId]) {
                        imgEl.src = screenshotLastSuccess[pcId];
                    }
                    imgEl.style.opacity = '1';
                }
                
                // Reset retry count sau 5 giây để thử lại
                setTimeout(() => {
                    screenshotRetryCount[pcId] = 0;
                }, 5000);
            }
        }
        
        function setupLoadingTimeout(pcId) {
            // Không cần loading timeout nữa - chỉ để màn hình đen
            // Function này giữ lại để tương thích nhưng không làm gì
        }
        
        // Auto refresh screenshots theo rate
        const screenshotRefreshIntervals = {};
        const screenshotRetryCount = {}; // Số lần retry cho mỗi PC
        const screenshotLastSuccess = {}; // Cache URL hình thành công cuối cùng
        const MAX_RETRY = 5; // Retry tối đa 5 lần
        
        function loadScreenshotWithRetry(pcId, retryCount = 0) {
            const imgEl = document.querySelector(`#screenshot-${pcId} img`);
            if (!imgEl) return;
            
            // Nếu đang maximize, không refresh
            if (maximizedPCId === pcId) return;
            
            // Tạo URL mới với timestamp
            const newUrl = `/api/pc/${pcId}/screenshot?t=${Date.now()}`;
            
            // Kiểm tra xem URL mới có khác URL hiện tại không
            if (imgEl.src === newUrl) {
                return; // Đã là URL mới nhất, không cần load lại
            }
            
            // Tạo image mới để test load trước - giữ hình cũ trong lúc chờ
            const testImg = new Image();
            
            testImg.onload = function() {
                // Load thành công - chỉ update src khi đã load xong (tránh nhấp nháy)
                // Đảm bảo giữ hình cũ cho đến khi hình mới sẵn sàng
                if (imgEl && imgEl.parentElement) {
                    // Lưu hình cũ trước khi update
                    const oldSrc = imgEl.src;
                    
                    // Update src - browser sẽ tự động hiển thị hình mới khi đã cache
                    imgEl.src = newUrl;
                    imgEl.style.opacity = '1';
                    
                    // Lưu URL thành công
                    screenshotLastSuccess[pcId] = newUrl;
                    screenshotRetryCount[pcId] = 0; // Reset retry count
                }
            };
            
            testImg.onerror = function() {
                // Load fail - giữ hình cũ, retry nếu chưa quá MAX_RETRY
                if (retryCount < MAX_RETRY) {
                    // Retry sau 200ms - giữ hình cũ trong lúc chờ
                    setTimeout(() => {
                        loadScreenshotWithRetry(pcId, retryCount + 1);
                    }, 200);
                } else {
                    // Đã retry hết - giữ hình cũ, không làm gì
                    if (screenshotLastSuccess[pcId] && imgEl) {
                        // Đảm bảo vẫn hiển thị hình cũ
                        if (imgEl.src !== screenshotLastSuccess[pcId]) {
                            imgEl.src = screenshotLastSuccess[pcId];
                        }
                        imgEl.style.opacity = '1';
                    }
                    // Reset retry count sau 5 giây để thử lại
                    setTimeout(() => {
                        screenshotRetryCount[pcId] = 0;
                    }, 5000);
                }
            };
            
            // Bắt đầu load - giữ hình cũ cho đến khi load xong
            // Browser sẽ cache hình cũ trong khi load hình mới
            testImg.src = newUrl;
        }
        
        function setupScreenshotAutoRefresh(pcId) {
            // Clear interval cũ nếu có
            if (screenshotRefreshIntervals[pcId]) {
                clearInterval(screenshotRefreshIntervals[pcId]);
            }
            
            // Khởi tạo retry count nếu chưa có
            if (!screenshotRetryCount[pcId]) {
                screenshotRetryCount[pcId] = 0;
            }
            
            // Nếu WebSocket đã connected, KHÔNG dùng HTTP polling - chỉ dùng WebSocket
            if (useWebSocket && socket && socket.connected) {
                console.log(`[WebSocket] Skipping HTTP polling for ${pcId} - using WebSocket`);
                return; // WebSocket sẽ push screenshots, không cần HTTP polling
            }
            
            // Nếu rate = 0 (manual) hoặc rate quá lớn, không auto refresh
            if (currentRefreshRate === 0 || currentRefreshRate > 5000) {
                return;
            }
            
            // Refresh screenshot theo rate với retry logic
            screenshotRefreshIntervals[pcId] = setInterval(() => {
                loadScreenshotWithRetry(pcId, 0);
            }, currentRefreshRate);
        }
        
        let controllingPC = null;
        let screenshotScale = {};
        let maximizedPCId = null;
        let maximizedScale = {};
        let maximizedResolution = {};  // Lưu screen resolution của mỗi PC
        let pcMap = null;  // Map PC ID -> PC data từ /api/pcs
        
        function maximizeScreenshot(pcId) {
            const screenshot = document.getElementById(`screenshot-${pcId}`);
            const img = screenshot.querySelector('img');
            if (!img) return;
            
            const modal = document.getElementById('screenshot-modal');
            const modalImg = document.getElementById('screenshot-modal-img');
            const modalInfo = document.getElementById('screenshot-modal-info');
            
            // Lấy PC name và screen resolution từ PC data
            const pcCard = screenshot.closest('.pc-card');
            const pcName = pcCard.querySelector('h3').textContent;
            
            // Lấy screen resolution từ PC data (từ /api/pcs response)
            let pcResolution = null;
            const pcData = pcMap ? pcMap.get(pcId) : null;
            if (pcData && pcData.screen_resolution) {
                pcResolution = pcData.screen_resolution;
            }
            
            // Set image source với timestamp để refresh (với retry)
            loadMaximizedScreenshot(pcId, modalImg);
            
            // Hiển thị thông tin với resolution
            if (pcResolution) {
                modalInfo.textContent = `${pcName} (${pcResolution.width}x${pcResolution.height}) - Click để điều khiển | ESC để đóng`;
            } else {
                modalInfo.textContent = `${pcName} - Click để điều khiển | ESC để đóng`;
            }
            
            // Show modal
            modal.classList.add('active');
            maximizedPCId = pcId;
            
            // Lưu resolution để dùng cho scale
            if (pcResolution) {
                maximizedResolution[pcId] = pcResolution;
            }
            
            // Auto refresh screenshot trong fullscreen mode theo rate đã chọn
            if (window.maximizeRefreshInterval) {
                clearInterval(window.maximizeRefreshInterval);
            }
            
            // Trong fullscreen, dùng rate nhỏ hơn để realtime hơn (tối thiểu 100ms)
            const fullscreenRate = currentRefreshRate > 0 ? Math.min(currentRefreshRate, 200) : 200;
            
            window.maximizeRefreshInterval = setInterval(() => {
                if (maximizedPCId === pcId) {
                    loadMaximizedScreenshot(pcId, modalImg);
                } else {
                    clearInterval(window.maximizeRefreshInterval);
                }
            }, fullscreenRate);
            
            // Setup mouse controls cho fullscreen
            setupMaximizedMouseControls(pcId, modalImg);
            
            // Update scale khi image load
            modalImg.onload = () => {
                updateMaximizedScale(pcId, modalImg);
            };
            updateMaximizedScale(pcId, modalImg);
        }
        
        function loadMaximizedScreenshot(pcId, imgEl, retryCount = 0) {
            if (!imgEl || maximizedPCId !== pcId) return;
            
            const newUrl = `/api/pc/${pcId}/screenshot?t=${Date.now()}`;
            const testImg = new Image();
            
            testImg.onload = function() {
                // Chỉ update khi load thành công (tránh nhấp nháy) - giữ hình cũ cho đến khi có hình mới
                if (imgEl && imgEl.parentElement && imgEl.src !== newUrl) {
                    imgEl.src = newUrl;
                    imgEl.style.opacity = '1';
                    screenshotLastSuccess[pcId] = newUrl;
                }
            };
            
            testImg.onerror = function() {
                // Retry nếu chưa quá MAX_RETRY - giữ hình cũ trong lúc chờ
                if (retryCount < MAX_RETRY) {
                    setTimeout(() => {
                        loadMaximizedScreenshot(pcId, imgEl, retryCount + 1);
                    }, 200);
                } else {
                    // Giữ hình cũ nếu có - không làm gì
                    if (screenshotLastSuccess[pcId] && imgEl.src !== screenshotLastSuccess[pcId]) {
                        imgEl.src = screenshotLastSuccess[pcId];
                        imgEl.style.opacity = '1';
                    }
                }
            };
            
            // Bắt đầu load - giữ hình cũ cho đến khi load xong
            testImg.src = newUrl;
        }
        
        function closeMaximizeScreenshot() {
            const modal = document.getElementById('screenshot-modal');
            modal.classList.remove('active');
            maximizedPCId = null;
            maximizedScale = {};
            maximizedResolution = {};  // Clear resolution cache
            
            // Remove mouse handlers
            if (maximizedMouseHandlers) {
                const modalContent = document.getElementById('screenshot-modal-content');
                maximizedMouseHandlers.forEach(handler => {
                    const target = handler.target || modalContent;
                    target.removeEventListener(handler.type, handler.fn);
                });
                maximizedMouseHandlers = null;
            }
            
            // Stop auto refresh
            if (window.maximizeRefreshInterval) {
                clearInterval(window.maximizeRefreshInterval);
                window.maximizeRefreshInterval = null;
            }
        }
        
        // Close on ESC key
        document.addEventListener('keydown', (e) => {
            if (e.key === 'Escape' && maximizedPCId) {
                closeMaximizeScreenshot();
            }
        });
        
        function updateMaximizedScale(pcId, img) {
            if (!img || !img.naturalWidth || !img.naturalHeight) return;
            
            const imgRect = img.getBoundingClientRect();
            const modalContent = document.getElementById('screenshot-modal-content');
            const contentRect = modalContent.getBoundingClientRect();
            
            // QUAN TRỌNG: Nếu có screen resolution, scale dựa trên resolution thực của PC
            // Thay vì dùng naturalWidth/naturalHeight của image (đã bị resize)
            if (maximizedResolution[pcId]) {
                const resolution = maximizedResolution[pcId];
                // Scale dựa trên resolution thực của PC, không phải kích thước image đã resize
                maximizedScale[pcId] = {
                    scaleX: resolution.width / imgRect.width,
                    scaleY: resolution.height / imgRect.height,
                    offsetX: imgRect.left,
                    offsetY: imgRect.top
                };
            } else {
                // Fallback: Dùng naturalWidth/naturalHeight nếu không có resolution
                maximizedScale[pcId] = {
                    scaleX: img.naturalWidth / imgRect.width,
                    scaleY: img.naturalHeight / imgRect.height,
                    offsetX: imgRect.left,
                    offsetY: imgRect.top
                };
            }
        }
        
        let maximizedMouseHandlers = null;
        
        function setupMaximizedMouseControls(pcId, img) {
            const modalContent = document.getElementById('screenshot-modal-content');
            
            // Remove old handlers nếu có
            if (maximizedMouseHandlers) {
                maximizedMouseHandlers.forEach(handler => {
                    modalContent.removeEventListener(handler.type, handler.fn);
                });
            }
            
            // Tạo handlers mới
            maximizedMouseHandlers = [];
            
            // Click handler - cho phép click vào img để điều khiển
            const clickHandler = (e) => {
                // Chỉ skip nếu click vào button hoặc info
                if (e.target.classList.contains('screenshot-modal-close') || e.target.classList.contains('screenshot-modal-info')) {
                    return;
                }
                if (!maximizedScale[pcId]) return;
                const scale = maximizedScale[pcId];
                const x = Math.round((e.clientX - scale.offsetX) * scale.scaleX);
                const y = Math.round((e.clientY - scale.offsetY) * scale.scaleY);
                const button = e.button === 2 ? 'right' : (e.button === 1 ? 'middle' : 'left');
                sendCommand(pcId, 'mouse_click', {x, y, button, double: false});
            };
            modalContent.addEventListener('click', clickHandler);
            maximizedMouseHandlers.push({type: 'click', fn: clickHandler});
            
            // Double click handler - cho phép double click vào img
            const dblclickHandler = (e) => {
                if (e.target.classList.contains('screenshot-modal-close') || e.target.classList.contains('screenshot-modal-info')) {
                    return;
                }
                if (!maximizedScale[pcId]) return;
                const scale = maximizedScale[pcId];
                const x = Math.round((e.clientX - scale.offsetX) * scale.scaleX);
                const y = Math.round((e.clientY - scale.offsetY) * scale.scaleY);
                sendCommand(pcId, 'mouse_click', {x, y, button: 'left', double: true});
            };
            modalContent.addEventListener('dblclick', dblclickHandler);
            maximizedMouseHandlers.push({type: 'dblclick', fn: dblclickHandler});
            
            // Right click handler - cho phép right click vào img
            const contextmenuHandler = (e) => {
                e.preventDefault();
                if (e.target.classList.contains('screenshot-modal-close') || e.target.classList.contains('screenshot-modal-info')) {
                    return;
                }
                if (!maximizedScale[pcId]) return;
                const scale = maximizedScale[pcId];
                const x = Math.round((e.clientX - scale.offsetX) * scale.scaleX);
                const y = Math.round((e.clientY - scale.offsetY) * scale.scaleY);
                sendCommand(pcId, 'mouse_click', {x, y, button: 'right', double: false});
            };
            modalContent.addEventListener('contextmenu', contextmenuHandler);
            maximizedMouseHandlers.push({type: 'contextmenu', fn: contextmenuHandler});
            
            // Scroll handler - cho phép scroll trên img
            const wheelHandler = (e) => {
                e.preventDefault();
                if (e.target.classList.contains('screenshot-modal-close') || e.target.classList.contains('screenshot-modal-info')) {
                    return;
                }
                if (!maximizedScale[pcId]) return;
                const scale = maximizedScale[pcId];
                const x = Math.round((e.clientX - scale.offsetX) * scale.scaleX);
                const y = Math.round((e.clientY - scale.offsetY) * scale.scaleY);
                const delta = e.deltaY > 0 ? -3 : 3;
                sendCommand(pcId, 'mouse_scroll', {x, y, delta});
            };
            modalContent.addEventListener('wheel', wheelHandler);
            maximizedMouseHandlers.push({type: 'wheel', fn: wheelHandler});
            
            // Resize handler
            const resizeHandler = () => {
                if (maximizedPCId === pcId) {
                    updateMaximizedScale(pcId, img);
                }
            };
            window.addEventListener('resize', resizeHandler);
            maximizedMouseHandlers.push({type: 'resize', fn: resizeHandler, target: window});
        }
        
        function toggleControl(pcId) {
            const panel = document.getElementById(`control-${pcId}`);
            const btn = event.target;
            if (panel.classList.contains('active')) {
                panel.classList.remove('active');
                btn.textContent = '🎮 Hiện Điều Khiển';
                controllingPC = null;
            } else {
                panel.classList.add('active');
                btn.textContent = '🎮 Ẩn Điều Khiển';
                controllingPC = pcId;
            }
        }
        
        function openPCRemoteDashboard(pcId) {
            // Mở Remote Dashboard của PC client qua public URL
            // Sử dụng Relay Server's public URL để proxy đến PC client
            if (currentPublicUrl) {
                const remoteUrl = `${currentPublicUrl}/remote/pc/${pcId}`;
                window.open(remoteUrl, '_blank');
                console.log(`[Relay] Opening Remote Dashboard for PC: ${pcId} via ${remoteUrl}`);
            } else {
                // Fallback: Gửi command để PC client mở local
                sendCommand(pcId, 'open_remote_dashboard', {});
                console.log(`[Relay] Opening Remote Dashboard for PC: ${pcId} (local fallback)`);
            }
        }
        
        function setupMouseControls(pcId) {
            const screenshot = document.getElementById(`screenshot-${pcId}`);
            if (!screenshot) return;
            
            const img = screenshot.querySelector('img');
            if (!img) return;
            
            // Tính scale khi ảnh được scale để fit
            function updateScale() {
                const rect = screenshot.getBoundingClientRect();
                const imgRect = img.getBoundingClientRect();
                screenshotScale[pcId] = {
                    scaleX: img.naturalWidth / imgRect.width,
                    scaleY: img.naturalHeight / imgRect.height,
                    offsetX: imgRect.left - rect.left,
                    offsetY: imgRect.top - rect.top
                };
            }
            
            img.addEventListener('load', updateScale);
            window.addEventListener('resize', updateScale);
            updateScale();
            
            // Click events
            screenshot.addEventListener('click', (e) => {
                if (!screenshotScale[pcId]) return;
                const scale = screenshotScale[pcId];
                const x = Math.round((e.clientX - screenshot.getBoundingClientRect().left - scale.offsetX) * scale.scaleX);
                const y = Math.round((e.clientY - screenshot.getBoundingClientRect().top - scale.offsetY) * scale.scaleY);
                
                const button = e.button === 2 ? 'right' : (e.button === 1 ? 'middle' : 'left');
                sendCommand(pcId, 'mouse_click', {x, y, button, double: false});
            });
            
            // Double click - maximize screenshot
            screenshot.addEventListener('dblclick', (e) => {
                // Double click để maximize
                maximizeScreenshot(pcId);
            });
            
            // Right click
            screenshot.addEventListener('contextmenu', (e) => {
                e.preventDefault();
                if (!screenshotScale[pcId]) return;
                const scale = screenshotScale[pcId];
                const x = Math.round((e.clientX - screenshot.getBoundingClientRect().left - scale.offsetX) * scale.scaleX);
                const y = Math.round((e.clientY - screenshot.getBoundingClientRect().top - scale.offsetY) * scale.scaleY);
                sendCommand(pcId, 'mouse_click', {x, y, button: 'right', double: false});
            });
            
            // Scroll
            screenshot.addEventListener('wheel', (e) => {
                e.preventDefault();
                if (!screenshotScale[pcId]) return;
                const scale = screenshotScale[pcId];
                const x = Math.round((e.clientX - screenshot.getBoundingClientRect().left - scale.offsetX) * scale.scaleX);
                const y = Math.round((e.clientY - screenshot.getBoundingClientRect().top - scale.offsetY) * scale.scaleY);
                const delta = e.deltaY > 0 ? -3 : 3;
                sendCommand(pcId, 'mouse_scroll', {x, y, delta});
            });
            
            // Mouse move (optional - có thể bật nếu cần)
            let moveTimeout = null;
            screenshot.addEventListener('mousemove', (e) => {
                // Chỉ gửi move mỗi 100ms để không spam
                if (moveTimeout) return;
                moveTimeout = setTimeout(() => {
                    if (!screenshotScale[pcId]) return;
                    const scale = screenshotScale[pcId];
                    const x = Math.round((e.clientX - screenshot.getBoundingClientRect().left - scale.offsetX) * scale.scaleX);
                    const y = Math.round((e.clientY - screenshot.getBoundingClientRect().top - scale.offsetY) * scale.scaleY);
                    // Uncomment nếu muốn enable mouse move
                    // sendCommand(pcId, 'mouse_move', {x, y});
                    moveTimeout = null;
                }, 100);
            });
        }
        
        function sendCommand(pcId, command, params) {
            fetch(`/api/pc/${pcId}/control`, {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({command, params})
            })
            .then(res => res.json())
            .then(data => {
                if (data.success) {
                    console.log(`Command ${command} sent to ${pcId}`);
                } else {
                    console.error('Error:', data.error);
                }
            })
            .catch(err => console.error('Error sending command:', err));
        }
        
        function sendKeyboard(pcId) {
            const input = document.getElementById(`keyboard-${pcId}`);
            const text = input.value;
            if (text) {
                sendCommand(pcId, 'keyboard', {keys: text, press: true, release: true});
                input.value = '';
            }
        }
        
        // Initial refresh
        refreshAll();
        
        // Nếu WebSocket không available, dùng HTTP polling
        if (!useWebSocket || !socket || !socket.connected) {
            console.log('[WebSocket] Using HTTP polling as fallback');
            // HTTP polling vẫn chạy như backup
        } else {
            console.log('[WebSocket] Using WebSocket for realtime updates');
            // Giảm HTTP polling frequency nếu có WebSocket
            if (refreshInterval) {
                clearInterval(refreshInterval);
            }
            // Chỉ refresh mỗi 10 giây để sync (WebSocket sẽ handle realtime)
            refreshInterval = setInterval(refreshAll, 10000);
        }
    </script>
</body>
</html>
"""

# HTML Template cho Remote Control Dashboard (từ tất cả PC clients)
REMOTE_DASHBOARD_HTML = """
<!DOCTYPE html>
<html>
<head>
    <title>Remote Control Dashboard - Relay Server</title>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: #1e1e1e;
            color: #e0e0e0;
            padding: 20px;
        }
        .header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 30px;
            padding-bottom: 20px;
            border-bottom: 1px solid #3e3e42;
        }
        .header h1 {
            font-size: 24px;
            color: #ffffff;
        }
        .header-actions {
            display: flex;
            gap: 10px;
        }
        .btn {
            background: #007acc;
            color: white;
            border: none;
            padding: 10px 20px;
            border-radius: 4px;
            cursor: pointer;
            font-size: 14px;
            transition: background 0.2s;
        }
        .btn:hover {
            background: #005a9e;
        }
        .btn-secondary {
            background: #3e3e42;
        }
        .btn-secondary:hover {
            background: #4e4e52;
        }
        .stats {
            display: flex;
            gap: 20px;
            margin-bottom: 30px;
        }
        .stat-card {
            background: #252526;
            border: 1px solid #3e3e42;
            border-radius: 8px;
            padding: 20px;
            flex: 1;
        }
        .stat-label {
            font-size: 14px;
            color: #888888;
            margin-bottom: 10px;
        }
        .stat-value {
            font-size: 32px;
            font-weight: bold;
            color: #ffffff;
        }
        .stat-value.online {
            color: #4CAF50;
        }
        .stat-value.offline {
            color: #888888;
        }
        .devices-section {
            margin-top: 20px;
        }
        .devices-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 20px;
        }
        .devices-header h2 {
            font-size: 20px;
        }
        .device-list {
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(350px, 1fr));
            gap: 15px;
        }
        .device-card {
            background: #252526;
            border: 1px solid #3e3e42;
            border-radius: 8px;
            padding: 20px;
            transition: all 0.2s;
            cursor: pointer;
        }
        .device-card:hover {
            border-color: #007acc;
            box-shadow: 0 4px 12px rgba(0, 122, 204, 0.2);
        }
        .device-card.offline {
            opacity: 0.6;
        }
        .device-header {
            display: flex;
            align-items: center;
            gap: 15px;
            margin-bottom: 15px;
        }
        .device-icon {
            width: 48px;
            height: 48px;
            border-radius: 8px;
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 24px;
            background: #3e3e42;
        }
        .device-icon.online {
            background: #4CAF50;
        }
        .device-icon.offline {
            background: #666666;
        }
        .device-info {
            flex: 1;
        }
        .device-name {
            font-size: 18px;
            font-weight: bold;
            color: #ffffff;
            margin-bottom: 5px;
        }
        .device-pc {
            font-size: 12px;
            color: #888888;
            margin-bottom: 3px;
        }
        .device-status {
            font-size: 14px;
            color: #888888;
        }
        .device-status.online {
            color: #4CAF50;
        }
        .device-preview {
            margin-top: 15px;
            border-radius: 4px;
            overflow: hidden;
            background: #000000;
            min-height: 200px;
            max-height: 400px;
            display: flex;
            align-items: center;
            justify-content: center;
        }
        .device-preview img {
            max-width: 100%;
            max-height: 100%;
            object-fit: contain;
        }
        .device-preview .no-image {
            color: #888888;
            font-size: 14px;
        }
    </style>
</head>
<body>
    <div class="header">
        <h1>🖥️ Remote Control Dashboard</h1>
        <div class="header-actions">
            <button class="btn btn-secondary" onclick="location.reload()">🔄 Refresh</button>
            <a href="/" class="btn btn-secondary">← Back to Relay Server</a>
        </div>
    </div>
    
    <div class="stats" id="stats">
        <div class="stat-card">
            <div class="stat-label">Total Instances</div>
            <div class="stat-value" id="statTotal">0</div>
        </div>
        <div class="stat-card">
            <div class="stat-label">Online</div>
            <div class="stat-value online" id="statOnline">0</div>
        </div>
        <div class="stat-card">
            <div class="stat-label">Offline</div>
            <div class="stat-value offline" id="statOffline">0</div>
        </div>
    </div>
    
    <div class="devices-section">
        <div class="devices-header">
            <h2>Remote Devices</h2>
        </div>
        <div class="device-list" id="deviceList">
            <div style="text-align: center; color: #888888; padding: 40px;">
                Đang tải...
            </div>
        </div>
    </div>
    
    <script>
        let refreshInterval = null;
        
        function refreshDevices() {
            fetch('/api/devices')
                .then(res => res.json())
                .then(data => {
                    updateUI(data);
                })
                .catch(err => {
                    console.error('Error:', err);
                });
        }
        
        // Cache để tránh tạo lại HTML mỗi lần
        const deviceCache = new Map();
        
        function updateUI(data) {
            const stats = data.stats || {};
            const devices = data.devices || [];
            
            // Update stats
            document.getElementById('statTotal').textContent = stats.total || 0;
            document.getElementById('statOnline').textContent = stats.online || 0;
            document.getElementById('statOffline').textContent = stats.offline || 0;
            
            // Update device list - chỉ update thay đổi, không tạo lại toàn bộ
            const deviceList = document.getElementById('deviceList');
            if (devices.length === 0) {
                deviceList.innerHTML = '<div style="text-align: center; color: #888888; padding: 40px;">Không có instances nào</div>';
                return;
            }
            
            // Tạo map device ID -> device
            const deviceMap = new Map();
            devices.forEach(device => {
                const deviceId = `${device.pc_id}:${device.index}`;
                deviceMap.set(deviceId, device);
            });
            
            // Update hoặc tạo mới cards
            devices.forEach(device => {
                const deviceId = `${device.pc_id}:${device.index}`;
                const isOnline = device.state === 'ON';
                const screenshotUrl = device.screenshot_url ? `${device.screenshot_url}?t=${Date.now()}` : null;
                
                let card = document.getElementById(`device-${deviceId}`);
                
                if (!card) {
                    // Tạo mới card
                    card = document.createElement('div');
                    card.id = `device-${deviceId}`;
                    card.className = `device-card ${isOnline ? '' : 'offline'}`;
                    card.onclick = () => openViewer(device.pc_id, device.index);
                    
                    card.innerHTML = `
                        <div class="device-header">
                            <div class="device-icon ${isOnline ? 'online' : 'offline'}" id="icon-${deviceId}">
                                ${isOnline ? '🟢' : '⚫'}
                            </div>
                            <div class="device-info">
                                <div class="device-name" id="name-${deviceId}">${device.name || `Instance ${device.index}`}</div>
                                <div class="device-pc" id="pc-${deviceId}">PC: ${device.pc_name || device.pc_id}</div>
                                <div class="device-status ${isOnline ? 'online' : ''}" id="status-${deviceId}">
                                    ${isOnline ? 'ONLINE' : 'OFFLINE'}
                                </div>
                            </div>
                        </div>
                        <div class="device-preview" id="preview-${deviceId}">
                            ${screenshotUrl ? 
                                `<img id="img-${deviceId}" src="${screenshotUrl}" alt="${device.name}" style="opacity: 0;" onload="this.style.opacity='1'" onerror="this.parentElement.innerHTML='<div class=\\'no-image\\'>No screenshot</div>'">` :
                                '<div class="no-image">No screenshot</div>'
                            }
                        </div>
                    `;
                    
                    deviceList.appendChild(card);
                } else {
                    // Update existing card - chỉ update thay đổi
                    const nameEl = document.getElementById(`name-${deviceId}`);
                    const pcEl = document.getElementById(`pc-${deviceId}`);
                    const statusEl = document.getElementById(`status-${deviceId}`);
                    const iconEl = document.getElementById(`icon-${deviceId}`);
                    const imgEl = document.getElementById(`img-${deviceId}`);
                    const previewEl = document.getElementById(`preview-${deviceId}`);
                    
                    if (nameEl) nameEl.textContent = device.name || `Instance ${device.index}`;
                    if (pcEl) pcEl.textContent = `PC: ${device.pc_name || device.pc_id}`;
                    if (statusEl) {
                        statusEl.textContent = isOnline ? 'ONLINE' : 'OFFLINE';
                        statusEl.className = `device-status ${isOnline ? 'online' : ''}`;
                    }
                    if (iconEl) {
                        iconEl.textContent = isOnline ? '🟢' : '⚫';
                        iconEl.className = `device-icon ${isOnline ? 'online' : 'offline'}`;
                    }
                    
                    // Update screenshot - chỉ update nếu URL thay đổi
                    if (screenshotUrl && imgEl) {
                        if (imgEl.src !== screenshotUrl) {
                            // Pre-load image trước khi update để tránh nhấp nháy
                            const testImg = new Image();
                            testImg.onload = function() {
                                imgEl.src = screenshotUrl;
                                imgEl.style.opacity = '1';
                            };
                            testImg.onerror = function() {
                                if (previewEl) {
                                    previewEl.innerHTML = '<div class="no-image">No screenshot</div>';
                                }
                            };
                            testImg.src = screenshotUrl;
                        }
                    } else if (!screenshotUrl && previewEl && !previewEl.querySelector('.no-image')) {
                        previewEl.innerHTML = '<div class="no-image">No screenshot</div>';
                    }
                    
                    // Update card class
                    card.className = `device-card ${isOnline ? '' : 'offline'}`;
                }
            });
            
            // Remove cards không còn tồn tại
            const existingCards = deviceList.querySelectorAll('.device-card');
            existingCards.forEach(card => {
                const deviceId = card.id.replace('device-', '');
                if (!deviceMap.has(deviceId)) {
                    card.remove();
                }
            });
        }
        
        function openViewer(pcId, instIndex) {
            // Mở viewer cho instance cụ thể
            window.open(`/remote/viewer?pc=${pcId}&inst=${instIndex}`, '_blank');
        }
        
        // Auto refresh every 3 seconds - nhưng chỉ update thay đổi
        refreshDevices();
        refreshInterval = setInterval(refreshDevices, 3000);
        
        // Cleanup on page unload
        window.addEventListener('beforeunload', () => {
            if (refreshInterval) {
                clearInterval(refreshInterval);
            }
        });
    </script>
</body>
</html>
"""


class RelayServer:
    """Relay Server - Trung gian kết nối giữa Admin và PC clients"""
    
    def __init__(self, port=8000, auto_tunnel=True, tunnel_type='cloudflare'):
        """
        Args:
            port: Port local của Relay Server
            auto_tunnel: Tự động tạo public URL (Cloudflare/ngrok)
            tunnel_type: 'cloudflare' (miễn phí) hoặc 'ngrok'
        """
        self.port = port
        self.app = Flask(__name__)
        CORS(self.app)
        # WebSocket với keepalive settings để giữ connection sống
        self.socketio = SocketIO(
            self.app, 
            cors_allowed_origins="*", 
            async_mode='threading',
            ping_timeout=60,  # Timeout cho ping (60 giây)
            ping_interval=25,  # Gửi ping mỗi 25 giây
            logger=False,
            engineio_logger=False
        )
        self.server_thread = None
        self.running = False
        self.auto_tunnel = auto_tunnel
        self.tunnel_type = tunnel_type
        self.tunnel_manager = None
        self.public_url = None
        
        # Store PC clients data (key: pc_id, value: {data, last_update})
        self.pc_clients = {}
        self.pc_screenshots = {}  # Cache screenshots
        self.pc_instances = {}  # Cache instances từ mỗi PC: {pc_id: [{index, name, state, screenshot_path}]}
        self.pc_instance_screenshots = {}  # Cache screenshots của từng instance: {pc_id: {index: path}}
        
        # Refresh rate setting (ms) - mặc định 50ms (ultra fast, như Chrome Remote Desktop)
        self.refresh_rate = 50
        
        # Screenshot storage directory (VPS local storage)
        self.screenshot_storage_dir = os.environ.get('SCREENSHOT_STORAGE_DIR', '/opt/relay-server/screenshots')
        os.makedirs(self.screenshot_storage_dir, exist_ok=True)
        print(f"[RelayServer] 📁 Screenshot storage: {self.screenshot_storage_dir}")
        
        # Supabase integration (optional - có thể tắt nếu chỉ dùng VPS)
        self.supabase = None
        self._init_supabase()
        
        # Setup routes
        self._setup_routes()
        
        # Setup WebSocket events
        self._setup_socketio_events()
        
        # Cleanup thread - remove stale clients
        self._start_cleanup_thread()
    
    def _init_supabase(self):
        """Khởi tạo Supabase nếu có config"""
        if not SUPABASE_AVAILABLE:
            self.supabase_enabled = False
            self.supabase_url = None
            return
        
        try:
            supabase_url = os.environ.get('SUPABASE_URL')
            supabase_key = os.environ.get('SUPABASE_KEY')
            
            if supabase_url and supabase_key:
                self.supabase = SupabaseStorage(supabase_url, supabase_key)
                self.supabase_enabled = True
                self.supabase_url = supabase_url
                print("[RelayServer] ✅ Supabase enabled - Data will be saved to SQL")
            else:
                self.supabase = None
                self.supabase_enabled = False
                self.supabase_url = None
                print("[RelayServer] ⚠️ Supabase URL/KEY not set. Set SUPABASE_URL and SUPABASE_KEY env vars to enable.")
        except Exception as e:
            print(f"[RelayServer] ⚠️ Supabase init failed: {e}")
            self.supabase = None
            self.supabase_enabled = False
            self.supabase_url = None
    
    def _cleanup_old_screenshots(self, directory: str, max_files: int = 10):
        """Xóa screenshots cũ, chỉ giữ lại max_files files mới nhất"""
        try:
            if not os.path.exists(directory):
                return
            
            # Lấy tất cả files, sort theo thời gian modify (mới nhất trước)
            files = []
            for f in os.listdir(directory):
                filepath = os.path.join(directory, f)
                if os.path.isfile(filepath):
                    files.append((filepath, os.path.getmtime(filepath)))
            
            # Sort theo thời gian (mới nhất trước)
            files.sort(key=lambda x: x[1], reverse=True)
            
            # Xóa files cũ (giữ lại max_files files mới nhất)
            if len(files) > max_files:
                for filepath, _ in files[max_files:]:
                    try:
                        os.remove(filepath)
                    except Exception:
                        pass
        except Exception as e:
            # Không log error để tránh spam
            pass
    
    def _setup_socketio_events(self):
        """Setup WebSocket events"""
        
        @self.socketio.on('connect')
        def handle_connect(auth):
            """Client kết nối WebSocket"""
            print(f"[WebSocket] ✅ Client connected: {request.sid}")
            emit('connected', {'message': 'Connected to Relay Server'})
        
        @self.socketio.on('disconnect')
        def handle_disconnect():
            """Client ngắt kết nối"""
            print(f"[WebSocket] ❌ Client disconnected: {request.sid}")
            # Tìm và đánh dấu PC client là offline nếu disconnect
            for pc_id, pc_info in list(self.pc_clients.items()):
                if pc_info.get('socket_id') == request.sid:
                    pc_info['status'] = 'offline'
                    # Broadcast update
                    self.socketio.emit('pc_update', {
                        'pc_id': pc_id,
                        'status': 'offline'
                    }, room='admin')
        
        @self.socketio.on('ping')
        def handle_ping(data):
            """Heartbeat ping từ client - trả về pong"""
            emit('pong', {'timestamp': time.time()})
        
        @self.socketio.on('heartbeat')
        def handle_heartbeat(data):
            """Heartbeat từ client - cập nhật last_update"""
            pc_id = data.get('pc_id')
            if pc_id and pc_id in self.pc_clients:
                self.pc_clients[pc_id]['last_update'] = datetime.now()
                # Giữ connection sống
                emit('heartbeat_ack', {'timestamp': time.time()})
        
        @self.socketio.on('pc_register')
        def handle_pc_register(data):
            """PC client đăng ký qua WebSocket"""
            try:
                pc_id = data.get('id')
                pc_name = data.get('name', pc_id)
                instances_count = data.get('instances_count', 0)
                instances_online = data.get('instances_online', 0)
                
                if not pc_id:
                    emit('error', {'message': 'PC ID required'})
                    return
                
                # Store PC info với WebSocket session ID
                self.pc_clients[pc_id] = {
                    'id': pc_id,
                    'name': pc_name,
                    'ip': data.get('ip'),  # IP của PC client
                    'instances_count': instances_count,
                    'instances_online': instances_online,
                    'local_url': data.get('local_url', 'http://localhost:8080'),  # Remote Dashboard URL
                    'last_update': datetime.now(),
                    'status': 'online',
                    'socket_id': request.sid,  # Lưu WebSocket session ID
                    'screen_resolution': data.get('screen_resolution')  # Lưu độ phân giải màn hình
                }
                
                emit('registered', {'message': f'PC {pc_name} registered'})
                
                # Join room 'pc_clients' để nhận refresh rate updates
                join_room('pc_clients')
                
                # Broadcast update đến tất cả admin clients
                self.socketio.emit('pc_update', {
                    'pc_id': pc_id,
                    'pc_name': pc_name,
                    'instances_count': instances_count,
                    'instances_online': instances_online,
                    'status': 'online'
                }, room='admin')
                
                # Gửi refresh rate hiện tại cho PC client mới
                emit('refresh_rate_update', {'rate': self.refresh_rate})
                
            except Exception as e:
                emit('error', {'message': str(e)})
        
        @self.socketio.on('pc_upload_instances')
        def handle_upload_instances(data):
            """PC client upload instances qua WebSocket"""
            try:
                pc_id = data.get('pc_id')
                instances = data.get('instances', [])
                
                if not pc_id:
                    emit('error', {'message': 'PC ID required'})
                    return
                
                # QUAN TRỌNG: Tự động register PC nếu chưa có trong pc_clients
                if pc_id not in self.pc_clients:
                    print(f"[RelayServer] ⚠️ PC {pc_id} not registered, auto-registering from instances upload")
                    # Tự động register PC với thông tin cơ bản
                    instances_count = len(instances)
                    instances_online = sum(1 for inst in instances if inst.get('state') == 'ON')
                    self.pc_clients[pc_id] = {
                        'id': pc_id,
                        'name': data.get('pc_name', pc_id),
                        'ip': data.get('ip'),
                        'instances_count': instances_count,
                        'instances_online': instances_online,
                        'local_url': data.get('local_url', 'http://localhost:8080'),
                        'last_update': datetime.now(),
                        'status': 'online',
                        'socket_id': request.sid if hasattr(request, 'sid') else None
                    }
                    # Broadcast PC update đến admin
                    self.socketio.emit('pc_update', {
                        'pc_id': pc_id,
                        'pc_name': self.pc_clients[pc_id]['name'],
                        'instances_count': instances_count,
                        'instances_online': instances_online,
                        'status': 'online'
                    }, room='admin')
                
                # Store instances
                self.pc_instances[pc_id] = instances
                
                # Update PC info với instances data
                if pc_id in self.pc_clients:
                    self.pc_clients[pc_id]['instances_count'] = len(instances)
                    self.pc_clients[pc_id]['instances_online'] = sum(1 for inst in instances if inst.get('state') == 'ON')
                    self.pc_clients[pc_id]['last_update'] = datetime.now()
                
                # Lưu vào Supabase nếu có
                if self.supabase:
                    self.supabase.save_instances(pc_id, instances)
                
                # Broadcast update đến admin clients
                self.socketio.emit('instances_update', {
                    'pc_id': pc_id,
                    'instances': instances
                }, room='admin')
                
                emit('instances_uploaded', {'message': f'{len(instances)} instances uploaded'})
            except Exception as e:
                emit('error', {'message': str(e)})
        
        @self.socketio.on('pc_upload_screenshot')
        def handle_upload_screenshot(data):
            """PC client upload screenshot qua WebSocket (base64 hoặc URL từ Supabase)"""
            try:
                pc_id = data.get('pc_id')
                screenshot_data = data.get('screenshot')  # base64 string (nếu có)
                screenshot_url = data.get('screenshot_url')  # URL từ Supabase (nếu có)
                screenshot_type = data.get('type', 'fullscreen')  # 'fullscreen' or 'instance'
                inst_index = data.get('inst_index')
                
                if not pc_id:
                    emit('error', {'message': 'PC ID required'})
                    return
                
                # QUAN TRỌNG: Tự động register PC nếu chưa có trong pc_clients
                if pc_id not in self.pc_clients:
                    print(f"[RelayServer] ⚠️ PC {pc_id} not registered, auto-registering from screenshot upload")
                    # Tự động register PC với thông tin cơ bản
                    self.pc_clients[pc_id] = {
                        'id': pc_id,
                        'name': data.get('pc_name', pc_id),  # Lấy từ data nếu có
                        'ip': data.get('ip'),  # Lấy từ data nếu có
                        'instances_count': 0,
                        'instances_online': 0,
                        'local_url': data.get('local_url', 'http://localhost:8080'),
                        'last_update': datetime.now(),
                        'status': 'online',
                        'socket_id': request.sid if hasattr(request, 'sid') else None,
                        'screen_resolution': data.get('screen_resolution')  # Lưu độ phân giải nếu có
                    }
                    # Broadcast PC update đến admin
                    self.socketio.emit('pc_update', {
                        'pc_id': pc_id,
                        'pc_name': self.pc_clients[pc_id]['name'],
                        'instances_count': 0,
                        'instances_online': 0,
                        'status': 'online'
                    }, room='admin')
                
                # Update last_update để đánh dấu PC vẫn online
                if pc_id in self.pc_clients:
                    self.pc_clients[pc_id]['last_update'] = datetime.now()
                    if self.pc_clients[pc_id]['status'] != 'online':
                        self.pc_clients[pc_id]['status'] = 'online'
                        # Broadcast status change
                        self.socketio.emit('pc_update', {
                            'pc_id': pc_id,
                            'pc_name': self.pc_clients[pc_id]['name'],
                            'instances_count': self.pc_clients[pc_id].get('instances_count', 0),
                            'instances_online': self.pc_clients[pc_id].get('instances_online', 0),
                            'status': 'online'
                        }, room='admin')
                
                # Nếu có screenshot_url từ Supabase, dùng nó
                if screenshot_url:
                    if screenshot_type == 'instance' and inst_index is not None:
                        # Instance screenshot từ Supabase
                        if pc_id not in self.pc_instance_screenshots:
                            self.pc_instance_screenshots[pc_id] = {}
                        inst_index_str = str(inst_index)
                        # Lưu URL thay vì file path
                        self.pc_instance_screenshots[pc_id][inst_index_str] = screenshot_url
                        
                        # Broadcast đến admin clients
                        self.socketio.emit('instance_screenshot_update', {
                            'pc_id': pc_id,
                            'inst_index': inst_index_str,
                            'screenshot_url': screenshot_url  # Dùng URL từ Supabase
                        }, room='admin')
                    else:
                        # Fullscreen screenshot từ Supabase
                        self.pc_screenshots[pc_id] = screenshot_url  # Lưu URL thay vì file path
                        
                        # Broadcast đến admin clients
                        self.socketio.emit('screenshot_update', {
                            'pc_id': pc_id,
                            'screenshot_url': screenshot_url  # Dùng URL từ Supabase
                        }, room='admin')
                    
                    emit('screenshot_uploaded', {'message': 'Screenshot URL saved'})
                    return
                
                # Nếu không có URL, xử lý base64 như cũ
                if not screenshot_data:
                    emit('error', {'message': 'Screenshot data or URL required'})
                    return
                
                # Decode base64 và lưu file vào VPS storage
                import base64
                img_data = base64.b64decode(screenshot_data.split(',')[1] if ',' in screenshot_data else screenshot_data)
                
                if screenshot_type == 'instance' and inst_index is not None:
                    # Instance screenshot - lưu vào VPS storage
                    screenshot_dir = os.path.join(self.screenshot_storage_dir, pc_id, 'instances')
                    os.makedirs(screenshot_dir, exist_ok=True)
                    
                    if pc_id not in self.pc_instance_screenshots:
                        self.pc_instance_screenshots[pc_id] = {}
                    
                    # Normalize inst_index to string (consistent format)
                    inst_index_str = str(inst_index)
                    
                    # Detect format từ magic bytes
                    is_jpeg = img_data[:2] == b'\xff\xd8'
                    file_ext = '.jpg' if is_jpeg else '.png'
                    timestamp = int(time.time() * 1000)
                    filename = f"instance_{inst_index_str}_{timestamp}{file_ext}"
                    screenshot_path = os.path.join(screenshot_dir, filename)
                    
                    with open(screenshot_path, 'wb') as f:
                        f.write(img_data)
                    self.pc_instance_screenshots[pc_id][inst_index_str] = screenshot_path
                    
                    # Cleanup old screenshots
                    self._cleanup_old_screenshots(screenshot_dir, max_files=10)
                    
                    # Lưu vào Supabase nếu có
                    if self.supabase:
                        try:
                            self.supabase.save_screenshot(
                                pc_id, img_data, 'instance', int(inst_index) if inst_index_str.isdigit() else None
                            )
                        except Exception as e:
                            print(f"[RelayServer] Supabase save instance screenshot error: {e}")
                    
                    # Broadcast đến admin clients
                    self.socketio.emit('instance_screenshot_update', {
                        'pc_id': pc_id,
                        'inst_index': inst_index_str,
                        'screenshot_url': f"/api/instance-screenshot/{pc_id}/{inst_index_str}"
                    }, room='admin')
                else:
                    # Fullscreen screenshot - lưu vào VPS storage
                    screenshot_dir = os.path.join(self.screenshot_storage_dir, pc_id)
                    os.makedirs(screenshot_dir, exist_ok=True)
                    
                    # Detect format từ magic bytes
                    is_jpeg = img_data[:2] == b'\xff\xd8'
                    file_ext = '.jpg' if is_jpeg else '.png'
                    timestamp = int(time.time() * 1000)
                    filename = f"fullscreen_{timestamp}{file_ext}"
                    screenshot_path = os.path.join(screenshot_dir, filename)
                    
                    with open(screenshot_path, 'wb') as f:
                        f.write(img_data)
                    self.pc_screenshots[pc_id] = screenshot_path
                    
                    # Cleanup old screenshots
                    self._cleanup_old_screenshots(screenshot_dir, max_files=10)
                    
                    # Lưu vào Supabase nếu có
                    if self.supabase:
                        try:
                            self.supabase.save_screenshot(pc_id, img_data, 'fullscreen')
                        except Exception as e:
                            print(f"[RelayServer] Supabase save fullscreen screenshot error: {e}")
                    
                    # Broadcast đến admin clients
                    self.socketio.emit('screenshot_update', {
                        'pc_id': pc_id,
                        'screenshot_url': f"/api/pc/{pc_id}/screenshot"
                    }, room='admin')
                
                emit('screenshot_uploaded', {'message': 'Screenshot uploaded'})
            except Exception as e:
                emit('error', {'message': str(e)})
        
        @self.socketio.on('admin_join')
        def handle_admin_join():
            """Admin client join room để nhận updates"""
            join_room('admin')
            emit('admin_joined', {'message': 'Joined admin room'})
            # Gửi refresh rate hiện tại cho admin
            emit('refresh_rate_update', {'rate': self.refresh_rate})
        
        @self.socketio.on('set_refresh_rate')
        def handle_set_refresh_rate(data):
            """Admin set refresh rate - broadcast đến tất cả PC clients"""
            try:
                rate = int(data.get('rate', 200))
                # Validate rate
                if rate < 0:
                    rate = 0
                elif rate > 0 and rate < 20:
                    rate = 20  # Minimum 20ms (ultra fast, như Chrome Remote Desktop)
                elif rate > 10000:
                    rate = 10000  # Maximum 10s
                
                self.refresh_rate = rate
                
                # Broadcast đến tất cả PC clients
                self.socketio.emit('refresh_rate_update', {
                    'rate': rate
                }, room='pc_clients')
                
                # Cũng gửi đến admin clients
                self.socketio.emit('refresh_rate_update', {
                    'rate': rate
                }, room='admin')
                
                print(f"[RelayServer] 📊 Refresh rate set to {rate}ms, broadcasted to all clients")
                
            except Exception as e:
                emit('error', {'message': str(e)})
        
        @self.socketio.on('get_devices')
        def handle_get_devices():
            """Admin client request devices list"""
            try:
                devices = []
                stats = {'total': 0, 'online': 0, 'offline': 0}
                
                for pc_id, pc_data in self.pc_clients.items():
                    if pc_data.get('status') != 'online':
                        continue
                    
                    pc_name = pc_data.get('name', pc_id)
                    instances = self.pc_instances.get(pc_id, [])
                    
                    for inst in instances:
                        inst_index = inst.get('index')
                        inst_name = inst.get('name', f'Instance {inst_index}')
                        inst_state = inst.get('state', 'OFF')
                        
                        # Normalize inst_index to string (consistent format)
                        inst_index_str = str(inst_index)
                        device_id = f"{pc_id}:{inst_index_str}"
                        
                        # Lấy screenshot URL nếu có (check cả string và int format)
                        screenshot_url = None
                        if pc_id in self.pc_instance_screenshots:
                            # Try string format first
                            if inst_index_str in self.pc_instance_screenshots[pc_id]:
                                screenshot_path_or_url = self.pc_instance_screenshots[pc_id][inst_index_str]
                            # Try int format as fallback
                            elif isinstance(inst_index, int) and inst_index in self.pc_instance_screenshots[pc_id]:
                                screenshot_path_or_url = self.pc_instance_screenshots[pc_id][inst_index]
                            else:
                                screenshot_path_or_url = None
                            
                            if screenshot_path_or_url:
                                # Nếu là URL từ Supabase, dùng trực tiếp
                                if isinstance(screenshot_path_or_url, str) and screenshot_path_or_url.startswith('http'):
                                    screenshot_url = screenshot_path_or_url
                                # Nếu là file path và tồn tại, dùng API endpoint
                                elif os.path.exists(screenshot_path_or_url):
                                    screenshot_url = f"/api/instance-screenshot/{pc_id}/{inst_index_str}"
                        
                        devices.append({
                            'id': device_id,
                            'pc_id': pc_id,
                            'pc_name': pc_name,
                            'index': inst_index_str,
                            'name': inst_name,
                            'state': inst_state,
                            'screenshot_url': screenshot_url
                        })
                        
                        stats['total'] += 1
                        if inst_state == 'ON':
                            stats['online'] += 1
                        else:
                            stats['offline'] += 1
                
                emit('devices_list', {
                    'devices': devices,
                    'stats': stats
                })
            except Exception as e:
                emit('error', {'message': str(e)})
    
    def _setup_routes(self):
        """Setup Flask routes"""
        
        @self.app.route('/')
        def index():
            return render_template_string(RELAY_ADMIN_HTML)
        
        @self.app.route('/remote')
        @self.app.route('/remote/')
        def remote_dashboard():
            """Remote Control Dashboard - Hiển thị instances từ tất cả PC clients"""
            return render_template_string(REMOTE_DASHBOARD_HTML)
        
        @self.app.route('/remote/pc/<pc_id>')
        @self.app.route('/remote/pc/<pc_id>/<path:subpath>')
        def remote_pc_dashboard(pc_id, subpath=''):
            """Proxy Remote Dashboard của PC client cụ thể - Dùng public URL"""
            return self._proxy_to_pc_client(pc_id, subpath)
        
        @self.app.route('/remote/pc/<pc_id>/api/<path:api_path>')
        def remote_pc_api(pc_id, api_path):
            """Proxy API requests từ Remote Dashboard đến PC client"""
            return self._proxy_to_pc_client(pc_id, f'api/{api_path}')
        
        def _proxy_to_pc_client(self, pc_id, subpath=''):
            """Helper function để proxy requests đến PC client"""
            try:
                # Kiểm tra PC có online không
                if pc_id not in self.pc_clients:
                    return jsonify({'error': f'PC {pc_id} not found'}), 404
                
                pc_data = self.pc_clients[pc_id]
                if pc_data['status'] != 'online':
                    return jsonify({'error': f'PC {pc_id} is offline'}), 503
                
                # Lấy PC client's local URL từ data
                # Nếu có IP trong pc_data, dùng IP:8080, nếu không dùng local_url hoặc default
                pc_ip = pc_data.get('ip')
                if pc_ip and pc_ip not in ('127.0.0.1', 'localhost'):
                    # Dùng IP của PC client nếu có
                    pc_local_url = f'http://{pc_ip}:8080'
                else:
                    # Fallback: dùng local_url hoặc default
                    pc_local_url = pc_data.get('local_url', 'http://localhost:8080')
                
                # Proxy request đến PC client's Remote Dashboard
                import requests
                url = f'{pc_local_url}/{subpath}' if subpath else pc_local_url
                if request.query_string:
                    url += f'?{request.query_string.decode()}'
                
                # Forward request với headers
                headers = {}
                # Copy một số headers quan trọng
                if 'Content-Type' in request.headers:
                    headers['Content-Type'] = request.headers['Content-Type']
                if 'Accept' in request.headers:
                    headers['Accept'] = request.headers['Accept']
                
                # Forward request
                try:
                    if request.method == 'GET':
                        response = requests.get(url, headers=headers, timeout=10, allow_redirects=False)
                    elif request.method == 'POST':
                        response = requests.post(url, data=request.get_data(), headers=headers, timeout=10)
                    elif request.method == 'PUT':
                        response = requests.put(url, data=request.get_data(), headers=headers, timeout=10)
                    elif request.method == 'DELETE':
                        response = requests.delete(url, headers=headers, timeout=10)
                    else:
                        return jsonify({'error': 'Method not supported'}), 405
                    
                    # Return response
                    from flask import Response
                    # Fix content type và headers
                    response_headers = dict(response.headers)
                    # Remove headers không cần thiết
                    response_headers.pop('Content-Encoding', None)
                    response_headers.pop('Transfer-Encoding', None)
                    response_headers.pop('Connection', None)
                    
                    content = response.content
                    
                    # Nếu là HTML, inject JavaScript để rewrite API calls
                    if 'text/html' in response_headers.get('Content-Type', ''):
                        response_headers['Content-Type'] = 'text/html; charset=utf-8'
                        
                        # Inject script để rewrite API calls
                        try:
                            html_content = content.decode('utf-8', errors='ignore')
                            
                            # Tạo script để override fetch và XMLHttpRequest
                            api_rewrite_script = f"""
<script>
(function() {{
    // Override fetch để rewrite API calls
    const originalFetch = window.fetch;
    window.fetch = function(url, options) {{
        // Nếu là relative URL bắt đầu với /api/, rewrite nó
        if (typeof url === 'string' && url.startsWith('/api/')) {{
            url = '/remote/pc/{pc_id}/' + url;
        }}
        return originalFetch.call(this, url, options);
    }};
    
    // Override XMLHttpRequest để rewrite API calls
    const originalOpen = XMLHttpRequest.prototype.open;
    XMLHttpRequest.prototype.open = function(method, url, async, user, password) {{
        // Nếu là relative URL bắt đầu với /api/, rewrite nó
        if (typeof url === 'string' && url.startsWith('/api/')) {{
            url = '/remote/pc/{pc_id}/' + url;
        }}
        return originalOpen.call(this, method, url, async, user, password);
    }};
    
    console.log('[Proxy] API calls will be rewritten to /remote/pc/{pc_id}/api/...');
}})();
</script>
"""
                            
                            # Inject script trước </head> hoặc trước </body>
                            if '</head>' in html_content:
                                html_content = html_content.replace('</head>', api_rewrite_script + '</head>')
                            elif '</body>' in html_content:
                                html_content = html_content.replace('</body>', api_rewrite_script + '</body>')
                            else:
                                # Nếu không có head hoặc body, inject vào đầu
                                html_content = api_rewrite_script + html_content
                            
                            content = html_content.encode('utf-8')
                        except Exception as e:
                            print(f"[Relay] Warning: Could not inject API rewrite script: {e}")
                    
                    return Response(
                        content,
                        status=response.status_code,
                        headers=response_headers
                    )
                except requests.exceptions.ConnectionError:
                    # PC client không accessible - trả về thông báo
                    return jsonify({
                        'error': f'Cannot connect to PC {pc_id} Remote Dashboard',
                        'message': 'PC client may not be running Remote Dashboard on port 8080'
                    }), 503
                except requests.exceptions.Timeout:
                    return jsonify({
                        'error': f'Timeout connecting to PC {pc_id}',
                        'message': 'PC client may be slow or unreachable'
                    }), 504
            except Exception as e:
                return jsonify({'error': str(e)}), 500
        
        @self.app.route('/remote/<path:path>')
        def remote_proxy(path):
            """Proxy requests đến Remote Control Dashboard (localhost:8080) - Legacy route"""
            try:
                import requests
                # Proxy request đến localhost:8080 (Relay Server's local Remote Dashboard)
                url = f'http://localhost:8080/{path}'
                if request.query_string:
                    url += f'?{request.query_string.decode()}'
                
                # Forward request
                if request.method == 'GET':
                    response = requests.get(url, timeout=5)
                elif request.method == 'POST':
                    response = requests.post(url, data=request.get_data(), headers=dict(request.headers), timeout=5)
                else:
                    return jsonify({'error': 'Method not supported'}), 405
                
                # Return response
                from flask import Response
                return Response(
                    response.content,
                    status=response.status_code,
                    headers=dict(response.headers)
                )
            except requests.exceptions.ConnectionError:
                return jsonify({'error': 'Remote Control Dashboard không đang chạy'}), 503
            except Exception as e:
                return jsonify({'error': str(e)}), 500
        
        # ===== PC Client Registration =====
        @self.app.route('/api/register', methods=['POST'])
        def register_pc():
            """PC client đăng ký với relay server"""
            try:
                data = request.get_json()
                pc_id = data.get('id')
                pc_name = data.get('name', pc_id)
                instances_count = data.get('instances_count', 0)
                instances_online = data.get('instances_online', 0)
                
                if not pc_id:
                    return jsonify({'error': 'PC ID required'}), 400
                
                # Store PC info
                self.pc_clients[pc_id] = {
                    'id': pc_id,
                    'name': pc_name,
                    'ip': data.get('ip'),  # IP của PC client
                    'instances_count': instances_count,
                    'instances_online': instances_online,
                    'local_url': data.get('local_url', 'http://localhost:8080'),  # Remote Dashboard URL
                    'last_update': datetime.now(),
                    'status': 'online',
                    'screen_resolution': data.get('screen_resolution')  # Lưu độ phân giải màn hình
                }
                
                return jsonify({
                    'success': True,
                    'message': f'PC {pc_name} registered'
                })
            except Exception as e:
                return jsonify({'error': str(e)}), 500
        
        # ===== PC Client Upload Screenshot =====
        @self.app.route('/api/upload-screenshot', methods=['POST'])
        def upload_screenshot():
            """PC client upload screenshot lên relay server"""
            try:
                pc_id = request.form.get('pc_id')
                if not pc_id:
                    return jsonify({'error': 'PC ID required'}), 400
                
                # QUAN TRỌNG: Tự động register PC nếu chưa có trong pc_clients
                if pc_id not in self.pc_clients:
                    print(f"[RelayServer] ⚠️ PC {pc_id} not registered, auto-registering from screenshot upload")
                    # Tự động register PC với thông tin cơ bản
                    self.pc_clients[pc_id] = {
                        'id': pc_id,
                        'name': pc_id,  # Default name
                        'ip': request.remote_addr,  # IP từ request
                        'instances_count': 0,
                        'instances_online': 0,
                        'local_url': 'http://localhost:8080',
                        'last_update': datetime.now(),
                        'status': 'online'
                    }
                
                # Update last_update để đánh dấu PC vẫn online
                if pc_id in self.pc_clients:
                    self.pc_clients[pc_id]['last_update'] = datetime.now()
                    if self.pc_clients[pc_id]['status'] != 'online':
                        self.pc_clients[pc_id]['status'] = 'online'
                
                if 'screenshot' not in request.files:
                    return jsonify({'error': 'No screenshot file'}), 400
                
                file = request.files['screenshot']
                if file.filename == '':
                    return jsonify({'error': 'No file selected'}), 400
                
                # Save screenshot vào VPS storage (thay vì tempfile)
                screenshot_dir = os.path.join(self.screenshot_storage_dir, pc_id)
                os.makedirs(screenshot_dir, exist_ok=True)
                
                # Detect file extension từ content
                file_ext = '.jpg' if file.content_type == 'image/jpeg' else '.png'
                timestamp = int(time.time() * 1000)
                filename = f"fullscreen_{timestamp}{file_ext}"
                screenshot_path = os.path.join(screenshot_dir, filename)
                
                file.save(screenshot_path)
                self.pc_screenshots[pc_id] = screenshot_path
                
                # Cleanup old screenshots (giữ tối đa 10 files mới nhất)
                self._cleanup_old_screenshots(screenshot_dir, max_files=10)
                
                return jsonify({
                    'success': True,
                    'message': 'Screenshot uploaded'
                })
            except Exception as e:
                return jsonify({'error': str(e)}), 500
        
        @self.app.route('/api/upload-screenshot-url', methods=['POST'])
        def upload_screenshot_url():
            """PC client upload screenshot URL từ Supabase"""
            try:
                data = request.get_json()
                pc_id = data.get('pc_id')
                screenshot_url = data.get('screenshot_url')
                
                if not pc_id or not screenshot_url:
                    return jsonify({'error': 'PC ID and screenshot URL required'}), 400
                
                # QUAN TRỌNG: Tự động register PC nếu chưa có trong pc_clients
                if pc_id not in self.pc_clients:
                    print(f"[RelayServer] ⚠️ PC {pc_id} not registered, auto-registering from screenshot URL upload")
                    # Tự động register PC với thông tin cơ bản
                    self.pc_clients[pc_id] = {
                        'id': pc_id,
                        'name': pc_id,  # Default name
                        'ip': request.remote_addr,  # IP từ request
                        'instances_count': 0,
                        'instances_online': 0,
                        'local_url': 'http://localhost:8080',
                        'last_update': datetime.now(),
                        'status': 'online'
                    }
                
                # Update last_update để đánh dấu PC vẫn online
                if pc_id in self.pc_clients:
                    self.pc_clients[pc_id]['last_update'] = datetime.now()
                    if self.pc_clients[pc_id]['status'] != 'online':
                        self.pc_clients[pc_id]['status'] = 'online'
                
                # Lưu URL từ Supabase
                self.pc_screenshots[pc_id] = screenshot_url
                
                # Broadcast đến admin clients
                if hasattr(self, 'socketio'):
                    self.socketio.emit('screenshot_update', {
                        'pc_id': pc_id,
                        'screenshot_url': screenshot_url
                    }, room='admin')
                
                return jsonify({
                    'success': True,
                    'message': 'Screenshot URL saved'
                })
            except Exception as e:
                return jsonify({'error': str(e)}), 500
        
        @self.app.route('/api/upload-instances', methods=['POST'])
        def upload_instances():
            """PC client upload danh sách instances"""
            try:
                data = request.get_json()
                pc_id = data.get('pc_id')
                instances = data.get('instances', [])
                
                if not pc_id:
                    return jsonify({'error': 'PC ID required'}), 400
                
                # QUAN TRỌNG: Tự động register PC nếu chưa có trong pc_clients
                if pc_id not in self.pc_clients:
                    print(f"[RelayServer] ⚠️ PC {pc_id} not registered, auto-registering from instances upload")
                    # Tự động register PC với thông tin cơ bản
                    instances_count = len(instances)
                    instances_online = sum(1 for inst in instances if inst.get('state') == 'ON')
                    self.pc_clients[pc_id] = {
                        'id': pc_id,
                        'name': pc_id,  # Default name
                        'ip': request.remote_addr,  # IP từ request
                        'instances_count': instances_count,
                        'instances_online': instances_online,
                        'local_url': 'http://localhost:8080',
                        'last_update': datetime.now(),
                        'status': 'online'
                    }
                
                # Store instances
                self.pc_instances[pc_id] = instances
                
                # Update PC info với instances data
                if pc_id in self.pc_clients:
                    self.pc_clients[pc_id]['instances_count'] = len(instances)
                    self.pc_clients[pc_id]['instances_online'] = sum(1 for inst in instances if inst.get('state') == 'ON')
                    self.pc_clients[pc_id]['last_update'] = datetime.now()
                
                return jsonify({
                    'success': True,
                    'message': f'{len(instances)} instances uploaded'
                })
            except Exception as e:
                return jsonify({'error': str(e)}), 500
        
        @self.app.route('/api/upload-instance-screenshot', methods=['POST'])
        def upload_instance_screenshot():
            """PC client upload screenshot của một instance cụ thể"""
            try:
                pc_id = request.form.get('pc_id')
                inst_index = request.form.get('inst_index')
                
                if not pc_id or not inst_index:
                    return jsonify({'error': 'PC ID and instance index required'}), 400
                
                if 'screenshot' not in request.files:
                    return jsonify({'error': 'No screenshot file'}), 400
                
                file = request.files['screenshot']
                if file.filename == '':
                    return jsonify({'error': 'No file selected'}), 400
                
                # Save screenshot vào VPS storage
                screenshot_dir = os.path.join(self.screenshot_storage_dir, pc_id, 'instances')
                os.makedirs(screenshot_dir, exist_ok=True)
                
                if pc_id not in self.pc_instance_screenshots:
                    self.pc_instance_screenshots[pc_id] = {}
                
                # Normalize inst_index to string
                inst_index_str = str(inst_index)
                
                # Detect file extension
                file_ext = '.jpg' if file.content_type == 'image/jpeg' else '.png'
                timestamp = int(time.time() * 1000)
                filename = f"instance_{inst_index_str}_{timestamp}{file_ext}"
                screenshot_path = os.path.join(screenshot_dir, filename)
                
                file.save(screenshot_path)
                self.pc_instance_screenshots[pc_id][inst_index_str] = screenshot_path
                
                # Cleanup old screenshots
                self._cleanup_old_screenshots(screenshot_dir, max_files=10)
                
                # Lưu vào Supabase nếu có
                if self.supabase:
                    try:
                        file.seek(0)  # Reset file pointer
                        screenshot_bytes = file.read()
                        self.supabase.save_screenshot(
                            pc_id, screenshot_bytes, 'instance',
                            int(inst_index_str) if inst_index_str.isdigit() else None
                        )
                    except Exception as e:
                        print(f"[RelayServer] Supabase save instance screenshot error: {e}")
                
                return jsonify({
                    'success': True,
                    'message': 'Instance screenshot uploaded'
                })
            except Exception as e:
                return jsonify({'error': str(e)}), 500
        
        @self.app.route('/api/set-refresh-rate', methods=['POST'])
        def set_refresh_rate():
            """API endpoint để set refresh rate (HTTP fallback)"""
            try:
                data = request.get_json()
                rate = int(data.get('rate', 200))
                # Validate rate
                if rate < 0:
                    rate = 0
                elif rate > 0 and rate < 50:
                    rate = 50
                elif rate > 10000:
                    rate = 10000
                
                self.refresh_rate = rate
                
                # Broadcast đến tất cả PC clients qua WebSocket
                self.socketio.emit('refresh_rate_update', {
                    'rate': rate
                }, room='pc_clients')
                
                print(f"[RelayServer] 📊 Refresh rate set to {rate}ms via HTTP API")
                
                return jsonify({
                    'success': True,
                    'rate': rate,
                    'message': f'Refresh rate set to {rate}ms'
                })
            except Exception as e:
                return jsonify({'error': str(e)}), 500
        
        @self.app.route('/api/upload-instance-screenshot-url', methods=['POST'])
        def upload_instance_screenshot_url():
            """PC client upload instance screenshot URL từ Supabase"""
            try:
                data = request.get_json()
                pc_id = data.get('pc_id')
                inst_index = data.get('inst_index')
                screenshot_url = data.get('screenshot_url')
                
                if not pc_id or not inst_index or not screenshot_url:
                    return jsonify({'error': 'PC ID, instance index and screenshot URL required'}), 400
                
                # Lưu URL từ Supabase
                if pc_id not in self.pc_instance_screenshots:
                    self.pc_instance_screenshots[pc_id] = {}
                
                inst_index_str = str(inst_index)
                self.pc_instance_screenshots[pc_id][inst_index_str] = screenshot_url
                
                # Broadcast đến admin clients
                if hasattr(self, 'socketio'):
                    self.socketio.emit('instance_screenshot_update', {
                        'pc_id': pc_id,
                        'inst_index': inst_index_str,
                        'screenshot_url': screenshot_url
                    }, room='admin')
                
                return jsonify({
                    'success': True,
                    'message': 'Instance screenshot URL saved'
                })
            except Exception as e:
                return jsonify({'error': str(e)}), 500
        
        # ===== Remote Control Dashboard APIs =====
        @self.app.route('/api/devices')
        def get_devices():
            """Lấy danh sách tất cả instances từ tất cả PC clients"""
            try:
                devices = []
                stats = {'total': 0, 'online': 0, 'offline': 0}
                
                # Lặp qua tất cả PC clients
                for pc_id, pc_data in self.pc_clients.items():
                    if pc_data.get('status') != 'online':
                        continue
                    
                    pc_name = pc_data.get('name', pc_id)
                    instances = self.pc_instances.get(pc_id, [])
                    
                    # Lặp qua instances của PC này
                    for inst in instances:
                        inst_index = inst.get('index')
                        inst_name = inst.get('name', f'Instance {inst_index}')
                        inst_state = inst.get('state', 'OFF')
                        
                        # Normalize inst_index to string (consistent format)
                        inst_index_str = str(inst_index)
                        device_id = f"{pc_id}:{inst_index_str}"
                        
                        # Lấy screenshot URL nếu có (check cả string và int format)
                        screenshot_url = None
                        if pc_id in self.pc_instance_screenshots:
                            # Try string format first
                            if inst_index_str in self.pc_instance_screenshots[pc_id]:
                                screenshot_path_or_url = self.pc_instance_screenshots[pc_id][inst_index_str]
                            # Try int format as fallback
                            elif isinstance(inst_index, int) and inst_index in self.pc_instance_screenshots[pc_id]:
                                screenshot_path_or_url = self.pc_instance_screenshots[pc_id][inst_index]
                            else:
                                screenshot_path_or_url = None
                            
                            if screenshot_path_or_url:
                                # Nếu là URL từ Supabase, dùng trực tiếp
                                if isinstance(screenshot_path_or_url, str) and screenshot_path_or_url.startswith('http'):
                                    screenshot_url = screenshot_path_or_url
                                # Nếu là file path và tồn tại, dùng API endpoint
                                elif os.path.exists(screenshot_path_or_url):
                                    screenshot_url = f"/api/instance-screenshot/{pc_id}/{inst_index_str}"
                        
                        devices.append({
                            'id': device_id,
                            'pc_id': pc_id,
                            'pc_name': pc_name,
                            'index': inst_index_str,
                            'name': inst_name,
                            'state': inst_state,
                            'screenshot_url': screenshot_url
                        })
                        
                        stats['total'] += 1
                        if inst_state == 'ON':
                            stats['online'] += 1
                        else:
                            stats['offline'] += 1
                
                return jsonify({
                    'devices': devices,
                    'stats': stats
                })
            except Exception as e:
                return jsonify({'error': str(e)}), 500
        
        @self.app.route('/api/instance-screenshot/<pc_id>/<inst_index>')
        def get_instance_screenshot(pc_id, inst_index):
            """Serve screenshot của một instance (từ Supabase URL hoặc local file)"""
            try:
                if pc_id not in self.pc_instance_screenshots:
                    return jsonify({'error': 'PC not found'}), 404
                
                # Try string format first, then int format
                screenshot_path_or_url = None
                if inst_index in self.pc_instance_screenshots[pc_id]:
                    screenshot_path_or_url = self.pc_instance_screenshots[pc_id][inst_index]
                elif inst_index.isdigit() and int(inst_index) in self.pc_instance_screenshots[pc_id]:
                    screenshot_path_or_url = self.pc_instance_screenshots[pc_id][int(inst_index)]
                
                if not screenshot_path_or_url:
                    return jsonify({'error': 'Instance screenshot not found'}), 404
                
                # Nếu là URL từ Supabase, redirect
                if isinstance(screenshot_path_or_url, str) and screenshot_path_or_url.startswith('http'):
                    from flask import redirect
                    return redirect(screenshot_path_or_url, code=302)
                
                # Nếu là file path, send file
                if os.path.exists(screenshot_path_or_url):
                    from flask import send_file
                    return send_file(screenshot_path_or_url, mimetype='image/png')
                else:
                    return jsonify({'error': 'Screenshot file not found'}), 404
            except Exception as e:
                return jsonify({'error': str(e)}), 500
        
        # ===== Admin Dashboard APIs =====
        @self.app.route('/api/pcs')
        def get_pcs():
            """Admin lấy danh sách tất cả PC"""
            try:
                pcs = []
                stats = {'total': 0, 'online': 0, 'offline': 0}
                
                # Cleanup stale clients (offline > 30 seconds)
                now = datetime.now()
                for pc_id, pc_data in list(self.pc_clients.items()):
                    if (now - pc_data['last_update']).total_seconds() > 30:
                        pc_data['status'] = 'offline'
                
                for pc_id, pc_data in self.pc_clients.items():
                    stats['total'] += 1
                    if pc_data['status'] == 'online':
                        stats['online'] += 1
                    else:
                        stats['offline'] += 1
                    
                    pcs.append({
                        'id': pc_data['id'],
                        'name': pc_data['name'],
                        'status': pc_data['status'],
                        'instances_count': pc_data.get('instances_count', 0),
                        'instances_online': pc_data.get('instances_online', 0),
                        'last_seen': pc_data['last_update'].strftime('%H:%M:%S'),
                        'screen_resolution': pc_data.get('screen_resolution')  # Gửi độ phân giải màn hình
                    })
                
                return jsonify({
                    'pcs': pcs,
                    'stats': stats
                })
            except Exception as e:
                return jsonify({'error': str(e)}), 500
        
        @self.app.route('/api/pc/<pc_id>/screenshot')
        def get_pc_screenshot(pc_id):
            """Admin lấy screenshot của PC (từ Supabase URL hoặc local file)"""
            try:
                if pc_id in self.pc_screenshots:
                    screenshot_path_or_url = self.pc_screenshots[pc_id]
                    
                    # Nếu là URL từ Supabase, redirect hoặc proxy
                    if isinstance(screenshot_path_or_url, str) and screenshot_path_or_url.startswith('http'):
                        from flask import redirect
                        return redirect(screenshot_path_or_url, code=302)
                    
                    # Nếu là file path, send file
                    if os.path.exists(screenshot_path_or_url):
                        from flask import send_file
                        return send_file(screenshot_path_or_url, mimetype='image/png')
                    else:
                        return jsonify({'error': 'Screenshot file not found'}), 404
                else:
                    return jsonify({'error': 'Screenshot not found'}), 404
            except Exception as e:
                return jsonify({'error': str(e)}), 500
        
        @self.app.route('/api/supabase-status')
        def get_supabase_status():
            """Check Supabase status"""
            try:
                return jsonify({
                    'enabled': getattr(self, 'supabase_enabled', False),
                    'url': getattr(self, 'supabase_url', None),
                    'status': 'connected' if (getattr(self, 'supabase_enabled', False) and self.supabase) else 'disabled',
                    'message': 'Supabase is enabled' if getattr(self, 'supabase_enabled', False) else 'Supabase is not enabled'
                })
            except Exception as e:
                return jsonify({
                    'enabled': False,
                    'reason': str(e)
                })
        
        # ===== Webhook API - PC clients tự động cập nhật URL =====
        @self.app.route('/api/webhook/url-update', methods=['POST'])
        def webhook_url_update():
            """Webhook để PC clients cập nhật URL mới"""
            try:
                data = request.get_json()
                new_url = data.get('url')
                
                if not new_url or not new_url.startswith('http'):
                    return jsonify({'error': 'Invalid URL'}), 400
                
                # Cập nhật self.public_url nếu khác
                old_url = self.public_url
                if new_url != old_url:
                    self.public_url = new_url
                    print(f"[Webhook] 🔄 Public URL updated: {old_url or 'None'} → {new_url}")
                
                # Lưu URL vào file
                try:
                    from pathlib import Path
                    url_file = Path('relay_url.txt')
                    url_file.write_text(new_url, encoding='utf-8')
                    print(f"[Webhook] 💾 URL saved to relay_url.txt: {new_url}")
                except Exception as e:
                    print(f"[Webhook] ⚠️ Error saving URL: {e}")
                
                return jsonify({
                    'success': True,
                    'message': 'URL updated',
                    'url': new_url
                })
            except Exception as e:
                return jsonify({'error': str(e)}), 500
        
        @self.app.route('/api/webhook/get-url')
        def webhook_get_url():
            """PC clients và frontend lấy URL hiện tại"""
            try:
                # Ưu tiên lấy từ self.public_url (luôn được cập nhật mới nhất)
                if self.public_url:
                    return jsonify({
                        'success': True,
                        'url': self.public_url
                    })
                
                # Fallback: đọc từ file
                from pathlib import Path
                url_file = Path('relay_url.txt')
                if url_file.exists():
                    url = url_file.read_text(encoding='utf-8').strip()
                    if url:
                        # Cập nhật self.public_url từ file
                        self.public_url = url
                        return jsonify({
                            'success': True,
                            'url': url
                        })
                
                return jsonify({'error': 'URL not available'}), 404
            except Exception as e:
                return jsonify({'error': str(e)}), 500
        
        # ===== Remote Control APIs =====
        @self.app.route('/api/pc/<pc_id>/control', methods=['POST'])
        def control_pc(pc_id):
            """Forward input command từ Admin Dashboard đến PC client"""
            try:
                if pc_id not in self.pc_clients:
                    return jsonify({'error': 'PC not found'}), 404
                
                pc_data = self.pc_clients[pc_id]
                if pc_data['status'] != 'online':
                    return jsonify({'error': 'PC is offline'}), 400
                
                # Get command from request
                data = request.get_json()
                command = data.get('command')  # mouse_click, mouse_move, mouse_scroll, keyboard, show_ui
                params = data.get('params', {})
                
                # Forward to PC client (PC client sẽ poll hoặc có endpoint để nhận)
                # Lưu command vào queue để PC client lấy
                if not hasattr(self, 'pc_command_queue'):
                    self.pc_command_queue = {}
                
                if pc_id not in self.pc_command_queue:
                    self.pc_command_queue[pc_id] = []
                
                self.pc_command_queue[pc_id].append({
                    'command': command,
                    'params': params,
                    'timestamp': datetime.now().isoformat()
                })
                
                # Giữ queue nhỏ (chỉ 10 commands gần nhất)
                if len(self.pc_command_queue[pc_id]) > 10:
                    self.pc_command_queue[pc_id] = self.pc_command_queue[pc_id][-10:]
                
                return jsonify({
                    'success': True,
                    'message': f'Command {command} queued'
                })
            except Exception as e:
                return jsonify({'error': str(e)}), 500
        
        @self.app.route('/api/pc/<pc_id>/get-command', methods=['GET'])
        def get_pc_command(pc_id):
            """PC client lấy command từ queue (polling)"""
            try:
                if not hasattr(self, 'pc_command_queue'):
                    self.pc_command_queue = {}
                
                if pc_id not in self.pc_command_queue or not self.pc_command_queue[pc_id]:
                    return jsonify({'command': None})
                
                # Lấy command đầu tiên và xóa
                command = self.pc_command_queue[pc_id].pop(0)
                return jsonify(command)
            except Exception as e:
                return jsonify({'error': str(e)}), 500
    
    def _start_cleanup_thread(self):
        """Thread để cleanup stale clients"""
        def cleanup():
            while self.running:
                try:
                    time.sleep(10)
                    now = datetime.now()
                    for pc_id, pc_data in list(self.pc_clients.items()):
                        if (now - pc_data['last_update']).total_seconds() > 60:
                            # Mark as offline but keep in list
                            pc_data['status'] = 'offline'
                except Exception:
                    pass
        
        cleanup_thread = threading.Thread(target=cleanup, daemon=True)
        cleanup_thread.start()
    
    def _update_public_url(self, new_url):
        """Cập nhật public URL và lưu vào file + webhook"""
        if not new_url or not new_url.startswith('http'):
            return
        
        # Cập nhật self.public_url
        old_url = self.public_url
        self.public_url = new_url
        
        # Lưu vào file
        try:
            from pathlib import Path
            url_file = Path('relay_url.txt')
            url_file.write_text(new_url, encoding='utf-8')
            print(f"[Relay] 💾 URL saved to relay_url.txt: {new_url}")
        except Exception as e:
            print(f"[Relay] ⚠️ Error saving URL to file: {e}")
        
        # Cập nhật qua webhook (self-call)
        try:
            import requests
            requests.post(
                f"http://localhost:{self.port}/api/webhook/url-update",
                json={'url': new_url},
                timeout=2
            )
            if old_url != new_url:
                print(f"[Relay] 🔄 URL updated via webhook: {old_url or 'None'} → {new_url}")
        except Exception as e:
            print(f"[Relay] ⚠️ Error updating URL via webhook: {e}")
    
    def _start_url_monitor_thread(self):
        """Thread để theo dõi URL thay đổi từ tunnel manager"""
        def monitor_url():
            last_url = self.public_url
            check_count = 0
            while self.running and self.tunnel_manager:
                try:
                    time.sleep(5)  # Check mỗi 5 giây
                    if self.tunnel_manager:
                        current_url = self.tunnel_manager.get_public_url()
                        if current_url and current_url != last_url:
                            print(f"[Relay] 🔄 Detected URL change from tunnel: {last_url or 'None'} → {current_url}")
                            self._update_public_url(current_url)
                            last_url = current_url
                        elif not current_url and last_url:
                            # URL bị mất - giữ nguyên URL cũ
                            check_count += 1
                            if check_count > 12:  # Sau 1 phút không có URL mới
                                print(f"[Relay] ⚠️ Tunnel URL not available, keeping old URL: {last_url}")
                                check_count = 0
                except Exception as e:
                    # Ignore errors trong monitor thread
                    pass
        
        monitor_thread = threading.Thread(target=monitor_url, daemon=True)
        monitor_thread.start()
        print(f"[Relay] ✅ URL monitor thread started (checking every 5s)")
    
    def start(self):
        """Start relay server"""
        if self.running:
            return
        
        def run_server():
            try:
                self.socketio.run(self.app, host='0.0.0.0', port=self.port, debug=False, use_reloader=False, allow_unsafe_werkzeug=True)
            except Exception as e:
                print(f"[Relay] Server error: {e}")
        
        self.server_thread = threading.Thread(target=run_server, daemon=True)
        self.server_thread.start()
        self.running = True
        print(f"[Relay] ✅ Relay Server started at http://0.0.0.0:{self.port}")
        
        # Auto setup tunnel nếu được bật
        if self.auto_tunnel:
            try:
                from tunnel_manager import auto_setup_tunnel
                self.tunnel_manager = auto_setup_tunnel(self.port, self.tunnel_type)
                if self.tunnel_manager:
                    # Poll để đợi URL (tối đa 30 giây)
                    max_wait = 30
                    wait_count = 0
                    while wait_count < max_wait:
                        time.sleep(1)
                        self.public_url = self.tunnel_manager.get_public_url()
                        if self.public_url:
                            break
                        wait_count += 1
                    
                    if self.public_url:
                        print(f"[Relay] 🌐 Public URL: {self.public_url}")
                        print(f"[Relay] PC clients should connect to: {self.public_url}")
                        
                        # Cập nhật URL ngay lập tức (lưu file + webhook)
                        self._update_public_url(self.public_url)
                        
                        # Tự động mở trình duyệt với public URL
                        try:
                            # Đợi thêm 1 giây để đảm bảo server đã sẵn sàng
                            time.sleep(1)
                            webbrowser.open(self.public_url)
                            print(f"[Relay] 🌐 Đã tự động mở trình duyệt: {self.public_url}")
                        except Exception as e:
                            print(f"[Relay] ⚠️ Không thể mở trình duyệt tự động: {e}")
                            print(f"[Relay] Vui lòng mở trình duyệt và truy cập: {self.public_url}")
                        
                        # Start thread để theo dõi URL thay đổi từ tunnel manager
                        self._start_url_monitor_thread()
                    else:
                        print(f"[Relay] ⚠️ Tunnel started but URL not available yet")
                        # Mở localhost nếu không có public URL
                        try:
                            time.sleep(1)
                            local_url = f"http://localhost:{self.port}"
                            webbrowser.open(local_url)
                            print(f"[Relay] 🌐 Đã mở trình duyệt với local URL: {local_url}")
                        except Exception:
                            pass
                else:
                    print(f"[Relay] ⚠️ Could not create tunnel. Using local IP only.")
                    print(f"[Relay] PC clients should connect to: http://<RELAY_IP>:{self.port}")
                    # Mở localhost nếu không có tunnel
                    try:
                        time.sleep(1)
                        local_url = f"http://localhost:{self.port}"
                        webbrowser.open(local_url)
                        print(f"[Relay] 🌐 Đã mở trình duyệt với local URL: {local_url}")
                    except Exception:
                        pass
            except Exception as e:
                print(f"[Relay] ⚠️ Tunnel setup error: {e}")
                print(f"[Relay] PC clients should connect to: http://<RELAY_IP>:{self.port}")
                # Mở localhost nếu có lỗi
                try:
                    time.sleep(1)
                    local_url = f"http://localhost:{self.port}"
                    webbrowser.open(local_url)
                    print(f"[Relay] 🌐 Đã mở trình duyệt với local URL: {local_url}")
                except Exception:
                    pass
        else:
            print(f"[Relay] PC clients should connect to: http://<RELAY_IP>:{self.port}")
            # Mở localhost nếu không dùng tunnel
            try:
                time.sleep(1)
                local_url = f"http://localhost:{self.port}"
                webbrowser.open(local_url)
                print(f"[Relay] 🌐 Đã mở trình duyệt với local URL: {local_url}")
            except Exception:
                pass
    
    def stop(self):
        """Stop relay server"""
        self.running = False


if __name__ == '__main__':
    import sys
    
    # Parse arguments
    auto_tunnel = True
    tunnel_type = 'cloudflare'  # Mặc định dùng Cloudflare (miễn phí)
    
    if len(sys.argv) > 1:
        if sys.argv[1] == '--no-tunnel':
            auto_tunnel = False
        elif sys.argv[1] == '--ngrok':
            tunnel_type = 'ngrok'
        elif sys.argv[1] == '--cloudflare':
            tunnel_type = 'cloudflare'
    
    relay = RelayServer(port=8000, auto_tunnel=auto_tunnel, tunnel_type=tunnel_type)
    relay.start()
    
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n[Relay] Stopping...")
        if relay.tunnel_manager:
            relay.tunnel_manager.stop()
        relay.stop()

