# Workstation Manager - Project Plan

## 1. Project Overview

**Goal:** Create a lightweight, web-based dashboard to manage a remote workstation within a LAN. The system will run inside a Docker container and handleWake-on-LAN, health monitoring, remote shutdown, and automated idle-based power management.

## 2. Architecture

### 2.1. Stack
- **Backend:** Python + FastAPI (Lightweight, async, auto-generated API docs).
- **Frontend:** Single HTML file using Bootstrap/CSS (minimal JS).
- **Container:** Docker (Alpine Linux based).
- **Communication:** Ethernet (ARP) for WOL, SSH for remote commands and status.

### 2.2. Container Structure
The container will run on the "Server" (always-on machine) and target the "Workstation" (the machine to manage).

## 3. Features Specification

### 3.1. Wake-on-LAN (WOL)
- Uses `socket` library to send magic packets to the workstation's MAC address.
- **API:** `POST /api/wake`
- **Trigger:** Button on Web UI or external API call.

### 3.2. Health Monitoring
- **Method:** SSH connection check (or ping).
- **Status:**
  - `Online`: SSH responds successfully.
  - `Offline`: Connection refused or timeout.
- **Info Gathering (via SSH):**
  - CPU Load (`uptime` or `/proc/load`)
  - RAM Usage (`free -h`)
  - Disk Usage (`df -h`)
  - Active Users (`who`)
- **Web UI:** Dashboard displays current status and system info.

### 3.3. Remote Shutdown
- **Method:** SSH command: `sudo shutdown -h now` (requires sudoer permissions for the SSH user).
- **API:** `POST /api/shutdown`
- **Trigger:** Button on Web UI or external API call.

### 3.4. Idle Management (Auto-Off)
- **Logic:**
  - The system tracks the "Last Activity" timestamp. This updates whenever the system is woken up via WOL or if an explicit API "heartbeat" is called.
  - If the workstation is **Online** AND **Idle Mode is Enabled** (see 3.5), the system checks the idle time.
  - If idle time > `IDLE_THRESHOLD_MINUTES`, trigger shutdown.
- **Method:** A background polling thread in the container app runs every minute to check the state.

### 3.5. Manual Override (Safe Mode)
- **Problem:** The system cannot detect if the physical user powered on the machine manually.
- **Solution:** A "Disable Auto-Shutdown" toggle in the Web UI.
- **Behavior:**
  - Toggle **ON**: Auto-shutdown enabled (default for WOL sessions).
  - Toggle **OFF**: Auto-shutdown disabled (user is working manually).
- **Note:** The user must manually flip this toggle when they start a session and flip it back (or leave it; the next WOL wake resets it to ON).

## 4. Configuration (`config.yaml`)

All settings are centralized in a configuration file mapped into the container.

```yaml
workstation:
  # The IP or hostname of the target machine
  host: "192.168.1.100" 
  # SSH Port
  port: 22              
  # Username to SSH as
  user: "admin"          
  # Path to private key inside container (e.g., /app/keys/id_rsa)
  ssh_key_path: "/app/keys/id_rsa" 
  # The MAC address for WOL (XX:XX:XX:XX:XX:XX)
  mac_address: "aa:bb:cc:dd:ee:ff"

app:
  # Time in minutes of inactivity before auto-shutdown
  idle_timeout_minutes: 30
  # Interval in seconds to check workstation status
  check_interval_seconds: 60
```

## 5. Security Considerations

- **SSH Key:** Use a password-less private key dedicated to this container.
- **Sudoer:** The SSH user must be able to run `shutdown` without a password. This is achieved by adding a specific line to `/etc/sudoers` on the workstation:
  `user ALL=(ALL) NOPASSWD: /sbin/shutdown`
- **Network:** Ensure the Docker container is on the same subnet as the workstation (Bridge network or Host network).

## 6. API Specification

| Method | Endpoint        | Description                                   |
|--------|----------------|-----------------------------------------------|
| POST   | /api/wake      | Sends WOL packet                             |
| POST   | /api/shutdown  | Shuts down the workstation                   |
| GET    | /api/status    | Returns status and system info (JSON)         |
| POST   | /api/heartbeat | Resets the idle timer (for external tools)    |
| GET    | /api/config    | Returns current idle config (toggles)         |
| PUT    | /api/config    | Updates idle configuration (enable/disable) |

## 7. Implementation Steps

1.  **Prepare SSH Keys:** Generate key pair and configure sudoer on workstation.
2.  **Create `config.yaml`:** Fill in IP, MAC, credentials.
3.  **Build Docker Image:** Python + FastAPI + Paramiko (SSH lib).
4.  **Deploy:** Run container with `-v ./config.yaml:/app/config.yaml:ro` and `-v ~/.ssh/id_rsa:/app/keys/id_rsa:ro`.
5.  **Home Assistant Integration:** Use `rest_command` to call `/api/wake` and `/api/shutdown`.