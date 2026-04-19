好,帶你一步一步設定 Oracle Cloud。                                                                                                                                                                                  
                                                                                                                                                                                                                      
  Step 1：申請帳號                                                                                                                                                                                                    
                
  前往 https://www.oracle.com/cloud/free/                                                                                                                                                                             
  - 選地區建議選 Japan East (Tokyo) 或 South Korea Central (Seoul),台灣沒有 region 但這兩個延遲最低
  - 要填信用卡驗證身份,不會扣款

  ---
  Step 2：建立 VM

  登入後:
  1. 左上漢堡選單 → Compute → Instances → Create Instance
  2. 設定:
    - Image: Ubuntu 22.04
    - Shape: 點「Change Shape」→ 選 VM.Standard.E2.1.Micro（標示 Always Free）
    - SSH Key: 「Generate a key pair for me」→ 下載 private key（.key 檔）
  3. 按 Create,等 2 分鐘變綠色 Running

  ---
  Step 3：連進去

  記下你的 VM 公開 IP（在 Instance 詳情頁）,然後：

  ssh -i 你下載的.key ubuntu@<你的IP>

  Windows 用 PowerShell 或 VS Code Remote SSH 都可以。

  ---
  Step 4：環境安裝

  進去後依序跑：

  # 更新套件
  sudo apt update && sudo apt upgrade -y

  # 安裝 Python 套件建置工具（避免需要編譯相依套件時找不到 cc）
  sudo apt install -y build-essential python3-dev

  # 安裝 uv
  curl -LsSf https://astral.sh/uv/install.sh | sh
  source ~/.local/bin/env

  # Playwright 需要的系統依賴
  sudo apt install -y libglib2.0-0 libnss3 libatk1.0-0 libatk-bridge2.0-0 \
    libcups2 libdrm2 libxkbcommon0 libxcomposite1 libxdamage1 libxfixes3 \
    libxrandr2 libgbm1 libpango-1.0-0 libasound2

  ---
  Step 5：部署專案

  這一步是在本機 Windows PowerShell 執行，把本機專案傳到 Oracle VM。
  `-i` 後面要放 private key 檔案路徑，最後的 `ubuntu@IP:~/rent-radar/` 是雲端目的地。

  # 本機跑（Windows PowerShell）
  ssh -i "$HOME\.ssh\ssh-key-2026-04-16.key" ubuntu@138.2.2.61 "mkdir -p ~/rent-radar"
  scp -r -i "$HOME\.ssh\ssh-key-2026-04-16.key" "D:\Projects\rent-radar\*" ubuntu@138.2.2.61:~/rent-radar/

  然後回到 SSH：
  ssh -i "$HOME\.ssh\ssh-key-2026-04-16.key" ubuntu@138.2.2.61

  cd ~/rent-radar

  # 使用專案指定的 Python 3.12，避免 uv 自動選到太新的 Python 版本
  uv python install 3.12

  # 安裝依賴
  uv sync --python 3.12

  # 安裝 Chromium
  uv run --python 3.12 playwright install chromium

  ---
  Step 6：設定 .env

  .env 裡有 secrets,不應該用 scp 傳（雖然是私人機器）。在 SSH 裡直接建：

  nano ~/rent-radar/.env

  貼上你本機 .env 的內容,Ctrl+X → Y 儲存。

  ---
  Step 7：初始化 + 測試

  cd ~/rent-radar
  uv run --python 3.12 python setup_db.py
  uv run --python 3.12 python token_refresher.py   # 確認能抓到 token
  uv run --python 3.12 python probe_api.py         # 確認 API 通

  ---
  Step 8：設定 systemd 常駐服務

  sudo nano /etc/systemd/system/rent-radar.service

  貼入：

  [Unit]
  Description=591 Rent Radar Bot
  After=network.target

  [Service]
  Type=simple
  User=ubuntu
  WorkingDirectory=/home/ubuntu/rent-radar
  ExecStart=/home/ubuntu/.local/bin/uv run --python 3.12 python main.py
  Restart=on-failure
  RestartSec=30
  Environment=PYTHONIOENCODING=utf-8

  [Install]
  WantedBy=multi-user.target

  然後啟動：

  sudo systemctl daemon-reload
  sudo systemctl enable rent-radar
  sudo systemctl start rent-radar

  # 查看狀態
  sudo systemctl status rent-radar

  # 看 log
  sudo journalctl -u rent-radar -f

  ---
  申請帳號時有卡關就跟我說。帳號建好之後照這個流程走應該 30 分鐘內能跑起來。
