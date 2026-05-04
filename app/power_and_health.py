import paramiko
import socket
import struct
import asyncio
import re

async def send_wol_packet(mac_address: str):
    """Sends a Wake-on-LAN magic packet."""
    if len(mac_address) == 12:
        pass
    elif len(mac_address) == 17:
        mac_address = mac_address.replace(':', '').replace('-', '')
    else:
        raise ValueError("Incorrect MAC address format")

    data = b'\xff' * 6 + bytes.fromhex(mac_address) * 16
    
    # WOL is typically sent to the broadcast address
    # For Docker, this might need to be the host's broadcast or a specific IP
    # We'll use 255.255.255.255 as a common default for simplicity here.
    # In a real Docker setup, you might need to configure network_mode: "host"
    # or specify the broadcast IP of the Docker network.
    BROADCAST_IP = '255.255.255.255'
    WOL_PORT = 9

    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        s.sendto(data, (BROADCAST_IP, WOL_PORT))
    return {"message": "WOL packet sent"}

async def shutdown_workstation(host: str, port: int, user: str, key_path: str):
    """Shuts down the workstation via SSH."""
    try:
        client = paramiko.SSHClient()
        client.load_system_host_keys()
        client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        
        # Use a PrivateKey object directly
        private_key = paramiko.RSAKey.from_private_key_file(key_path)
        
        client.connect(hostname=host, port=port, username=user, pkey=private_key)
        
        # The command for shutdown, requires NOPASSWD in sudoers
        stdin, stdout, stderr = client.exec_command('sudo shutdown -h now')
        output = stdout.read().decode().strip()
        error = stderr.read().decode().strip()
        
        client.close()
        
        if error:
            return {"status": "error", "message": f"SSH command failed: {error}"}
        return {"status": "success", "message": f"Shutdown command sent: {output}"}
    except Exception as e:
        return {"status": "error", "message": f"Failed to connect or execute SSH command: {str(e)}"}

async def get_workstation_status(host: str, port: int, user: str, key_path: str):
    """
    Checks workstation status and gathers system info via SSH.
    Returns:
        dict: A dictionary containing status and system information.
    """
    status = "Offline"
    cpu_load = "N/A"
    ram_usage = "N/A"
    disk_usage = "N/A"
    active_users = "N/A"

    try:
        client = paramiko.SSHClient()
        client.load_system_host_keys()
        client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        
        private_key = paramiko.RSAKey.from_private_key_file(key_path)
        
        client.connect(hostname=host, port=port, username=user, pkey=private_key, timeout=5)
        status = "Online"

        # Get CPU Load
        stdin, stdout, stderr = client.exec_command('uptime')
        uptime_output = stdout.read().decode().strip()
        match = re.search(r'load average: ([\d.]+), ([\d.]+), ([\d.]+)', uptime_output)
        if match:
            cpu_load = f"{match.group(1)}, {match.group(2)}, {match.group(3)}"

        # Get RAM Usage
        stdin, stdout, stderr = client.exec_command('free -h')
        free_output = stdout.read().decode().strip()
        ram_lines = free_output.split('\n')
        if len(ram_lines) > 1:
            ram_data = ram_lines[1].split()
            if len(ram_data) >= 7:
                total_ram = ram_data[1]
                used_ram = ram_data[2]
                ram_usage = f"{used_ram} / {total_ram}"

        # Get Disk Usage
        stdin, stdout, stderr = client.exec_command('df -h /') # Check root partition
        df_output = stdout.read().decode().strip()
        df_lines = df_output.split('\n')
        if len(df_lines) > 1:
            disk_data = df_lines[1].split()
            if len(disk_data) >= 5:
                disk_usage = f"{disk_data[2]} / {disk_data[1]} ({disk_data[4]} used)"

        # Get Active Users
        stdin, stdout, stderr = client.exec_command('who')
        who_output = stdout.read().decode().strip()
        active_users = who_output.count('\n') + 1 if who_output else "0"
        
        client.close()

    except paramiko.AuthenticationException:
        status = "Offline (Authentication Error)"
    except paramiko.SSHException as e:
        status = f"Offline (SSH Error: {e})"
    except socket.timeout:
        status = "Offline (Connection Timeout)"
    except Exception as e:
        status = f"Offline (Error: {e})"
    
    return {
        "status": status,
        "cpu_load": cpu_load,
        "ram_usage": ram_usage,
        "disk_usage": disk_usage,
        "active_users": active_users
    }
