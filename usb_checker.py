import re
import winreg
import json
import os
import sys
from datetime import datetime

# Esas konfigurasiýa faýlynyň ady (Barça banklar bu faýlda saklanýar)
CONFIG_FILE = "authorized_usb.json"


def get_script_directory():
    """Skriptiň/exe-faýlynyň ýerleşýän katalogyny tapýar"""
    if getattr(sys, 'frozen', False):
        return os.path.dirname(sys.executable)
    else:
        return os.path.dirname(os.path.abspath(__file__))


def load_banks_config():
    """Barça banklaryň we olaryň USB sanawyny JSON faýlyndan ýükläýär"""
    script_dir = get_script_directory()
    config_path = os.path.join(script_dir, CONFIG_FILE)
    
    if os.path.exists(config_path):
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            return {}
    return {}


def save_banks_config(config_data):
    """Barça banklaryň konfigurasiýasyny JSON faýlyna saklaýar"""
    script_dir = get_script_directory()
    config_path = os.path.join(script_dir, CONFIG_FILE)
    
    with open(config_path, 'w', encoding='utf-8') as f:
        json.dump(config_data, f, indent=2, ensure_ascii=False)


    
    # Kodyň içinde bu funksiýany tapyp, şeýle üýtgediň:
def get_usb_devices_from_registry():
    """Windows reestrinden USB saklaýjy enjamlaryny çykarylýar"""
    usb_devices = []
    
    try:
        key = winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE,
            r"SYSTEM\CurrentControlSet\Enum\USBSTOR"
        )
    except PermissionError:
        print("\n" + "="*50)
        print("❌ HATA: RUGSAT YOK!")
        print("="*50)
        print("Bu programmany açmak üçin ADMINISTRATOR hukuklary gereklidir.")
        print("Nädip edilmeli:")
        print("1. Programma faýly (exe) üstünde sag tuşa basyň.")
        print("2. 'Administrator bolup işlet' (Run as administrator) diýeni saýlaň.")
        print("="*50)
        input("\nÇykmak üçin Enter basyň... ") # Programmany çalt ýapmazlyk üçin
        sys.exit(1)
    except WindowsError:
        print("Reestrde hiç hili USB saklaýjy tapylmady")
        return usb_devices
    
    # ... (eýýäm barlan kodlaryň galanyny üýtgetmäň)
    
    i = 0
    while True:
        try:
            device_class = winreg.EnumKey(key, i)
            i += 1
            
            class_key = winreg.OpenKey(key, device_class)
            parts = device_class.split('&')
            vendor = ""
            product = ""
            
            for part in parts:
                if part.startswith("Ven_"):
                    vendor = part[4:]
                elif part.startswith("Prod_"):
                    product = part[5:]
            
            j = 0
            while True:
                try:
                    instance_id = winreg.EnumKey(class_key, j)
                    j += 1
                    
                    instance_key = winreg.OpenKey(class_key, instance_id)
                    
                    friendly_name = ""
                    try:
                        friendly_name, _ = winreg.QueryValueEx(instance_key, "FriendlyName")
                    except WindowsError:
                        friendly_name = f"{vendor} {product}"
                    
                    hardware_id = ""
                    try:
                        hardware_id, _ = winreg.QueryValueEx(instance_key, "HardwareID")
                    except WindowsError:
                        hardware_id = ""

                    vid = ""
                    pid = ""
                    if hardware_id:
                        candidates = hardware_id if isinstance(hardware_id, (tuple, list)) else [hardware_id]
                        for candidate in candidates:
                            if not candidate:
                                continue
                            candidate = str(candidate)
                            for hw_part in re.split(r"[\\&]", candidate):
                                if hw_part.startswith("VID_"):
                                    vid = hw_part.replace("VID_", "")
                                elif hw_part.startswith("PID_"):
                                    pid = hw_part.replace("PID_", "")
                            if vid and pid:
                                break
                        
                    # Fallback: käwagt HardwareID ýok bolsa ýa-da PID tapylmasa,
                    # instance_id-de aýratyn VID/PID maglumatlary bolup biler.
                    if (not vid or not pid) and instance_id:
                        for hw_part in re.split(r"[\\&]", instance_id):
                            if hw_part.startswith("VID_"):
                                vid = hw_part.replace("VID_", "")
                            elif hw_part.startswith("PID_"):
                                pid = hw_part.replace("PID_", "")

                    device_info = {
                        "device_class": device_class,
                        "vendor": vendor,
                        "product": product,
                        "vid": vid,
                        "pid": pid,
                        "friendly_name": friendly_name,
                        "instance_id": instance_id
                    }
                    
                    usb_devices.append(device_info)
                    winreg.CloseKey(instance_key)
                    
                except WindowsError:
                    break
            
            winreg.CloseKey(class_key)
            
        except WindowsError:
            break
    
    winreg.CloseKey(key)
    return usb_devices


def compare_usb_devices(usb_devices, authorized_list):
    """USB enjamlaryny PID boýunça rugsat berlen sanaw bilen deňeşdirýär"""
    authorized = []
    unauthorized = []
    
    for device in usb_devices:
        pid = device.get("pid", "").lower()
        vid = device.get("vid", "").lower()
        product = device.get("product", "").lower()
        vendor = device.get("vendor", "").lower()
        
        is_authorized = False
        
        if pid:
            for auth in authorized_list:
                if auth.get("pid", "").lower() == pid:
                    auth_vid = auth.get("vid", "").lower()
                    if not auth_vid or auth_vid == vid:
                        is_authorized = True
                        break
        
        if not is_authorized:
            for auth in authorized_list:
                if (auth.get("product", "").lower() == product and
                    auth.get("vendor", "").lower() == vendor):
                    is_authorized = True
                    break
        
        if is_authorized:
            authorized.append(device)
        else:
            unauthorized.append(device)
    
    return authorized, unauthorized


def print_report(bank_name, authorized, unauthorized):
    """Konsola detally hasabat çap edýär"""
    print("\n" + "="*70)
    print(f"          USB ENJAM HOWPSUZLYK BARLAG HASABATY")
    print(f"          BANK: {bank_name.upper()}")
    print(f"          Senesi: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("="*70)
    
    print(f"\n📊 Reestrde jemi USB enjamlary: {len(authorized) + len(unauthorized)}")
    print(f"✅ Şu banka rugsat berlen: {len(authorized)}")
    print(f"❌ Rugsat berilmedik: {len(unauthorized)}")
    
    print("\n" + "-"*70)
    print("✅ RUGSAT BERLEN USB ENJAMLARY:")
    print("-"*70)
    if authorized:
        for i, device in enumerate(authorized, 1):
            print(f"\n  {i}. {device.get('friendly_name', 'Belgili dal')}")
            print(f"     Satyjy: {device.get('vendor', 'N/A')} | Önüm: {device.get('product', 'N/A')}")
            print(f"     VID: {device.get('vid', 'N/A')} | PID: {device.get('pid', 'N/A')}")
    else:
        print("  Hiç hili rugsat berlen enjamlar tapylmady")
    
    print("\n" + "-"*70)
    print("❌ RUGSAT BERILMEDIK USB ENJAMLARY (DIKKAT!):")
    print("-"*70)
    if unauthorized:
        for i, device in enumerate(unauthorized, 1):
            print(f"\n  {i}. {device.get('friendly_name', 'Belgili dal')}")
            print(f"     Satyjy: {device.get('vendor', 'N/A')} | Önüm: {device.get('product', 'N/A')}")
            print(f"     VID: {device.get('vid', 'N/A')} | PID: {device.get('pid', 'N/A')}")
    else:
        print("  🎉 Rugsat berilmedik enjamlar tapylmady - Hemme zat paket!")
    
    print("\n" + "="*70)
    if unauthorized:
        print("⚠️  GABARMAGA: Bu banka rugsat berilmedik USB enjamlary tapyldy!")
    else:
        print("✅ ÝAGDAÝ: Bu bank üçin barlaýan USB-ler hemme rugsatly")
    print("="*70 + "\n")


def save_report(bank_name, authorized, unauthorized):
    """Hasabaty faýla saklaýar (Bank ady boýunça)"""
    script_dir = get_script_directory()
    # Bank adyny faýl ady üçin giñişlendirilen we sûrətsiz edýäris
    safe_bank_name = "".join(c for c in bank_name if c.isalnum() or c in (' ', '_')).rstrip()
    report_file = os.path.join(script_dir, f"hasabat_{safe_bank_name}.txt")
    
    with open(report_file, 'w', encoding='utf-8') as f:
        f.write("="*70 + "\n")
        f.write(f"          USB ENJAM HOWPSUZLYK BARLAG HASABATY\n")
        f.write(f"          BANK: {bank_name.upper()}\n")
        f.write(f"          Senesi: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write("="*70 + "\n\n")
        
        f.write(f"Reestrde jemi: {len(authorized) + len(unauthorized)}\n")
        f.write(f"Rugsat berlen: {len(authorized)}\n")
        f.write(f"Rugsatsyz: {len(unauthorized)}\n\n")
        
        f.write("RUGSAT BERLEN:\n" + "-"*40 + "\n")
        for d in authorized:
            f.write(f"- {d.get('friendly_name')} | PID: {d.get('pid')}\n")
            
        f.write("\nRUGSATSYZ:\n" + "-"*40 + "\n")
        for d in unauthorized:
            f.write(f"- {d.get('friendly_name')} | PID: {d.get('pid')}\n")
            
    return report_file


def select_bank():
    """Ilki banki saýlaýan menyu"""
    config_data = load_banks_config()
    
    print("\n" + "="*50)
    print("    BANK SAÝLAW")
    print("="*50)
    
    banks = list(config_data.keys())
    
    if banks:
        print("  Bar bolan banklar:")
        for i, bank in enumerate(banks, 1):
            usb_count = len(config_data[bank])
            print(f"  [{i}] {bank} (Rugsat berlen USB: {usb_count} sany)")
    
    print(f"  [0] Täze bank goşmak")
    print("-"*50)
    
    choice = input("  Banki saýlaň (yada 0 basyn): ").strip()
    
    if choice == "0":
        new_bank = input("  Täze bankyň adyny giriziň: ").strip()
        if new_bank:
            if new_bank not in config_data:
                config_data[new_bank] = [] # Boş sanaw berýäris
                save_banks_config(config_data)
                print(f"  ✅ '{new_bank}' banky üstünlikli goşuldy!")
            return new_bank
        else:
            print("  ❌ Boş ad girizildi!")
            return None
    else:
        try:
            index = int(choice) - 1
            if 0 <= index < len(banks):
                return banks[index]
            else:
                print("  ❌ Nädogry san!")
                return None
        except ValueError:
            print("  ❌ Nädogry maglumat!")
            return None


def bank_management_menu(bank_name):
    """Saýlanan bank üçin USB barlag menýusy"""
    config_data = load_banks_config()
    
    while True:
        print("\n" + "="*50)
        print(f"    BANK: {bank_name.upper()}")
        print("="*50)
        print("  [1] Barlap, rugsat barlagyny geçirmek")
        print("  [2] Reestrde bar USB-leri görkezmek")
        print("  [3] Bu banka rugsatly USB goşmak")
        print("  [4] Bu bankyň rugsatly USB-lerini gör")
        print("  [5] Rugsatly sanawdan aýyrmak")
        print("  [6] Hasabaty faýla saklamak")
        print("  [9] Başga banka geçmek")
        print("  [0] Programmany çykarmak")
        print("="*50)
        
        choice = input("  Hilişi saýlaň: ").strip()
        
        # Sanawy täzeden okamaly, çünki başga ýerden üýtgedilip bilner
        config_data = load_banks_config()
        authorized_list = config_data.get(bank_name, [])
        
        if choice == "1":
            usb_devices = get_usb_devices_from_registry()
            authorized, unauthorized = compare_usb_devices(usb_devices, authorized_list)
            print_report(bank_name, authorized, unauthorized)
            
        elif choice == "2":
            usb_devices = get_usb_devices_from_registry()
            print(f"\n📋 Kompyuterde tapylan USB enjamlary (jemi {len(usb_devices)}):")
            print("-"*60)
            for i, device in enumerate(usb_devices, 1):
                print(f"  {i}. {device.get('friendly_name', 'Belgili dal')}")
                print(f"     VID: {device.get('vid', 'N/A')} | PID: {device.get('pid', 'N/A')}")
                
        elif choice == "3":
            usb_devices = get_usb_devices_from_registry()
            if not usb_devices:
                print("Hiç hili USB tapylmady")
                continue
                
            print("\n📋 Rugsat bermek isleýän USB-i saýlaň:")
            for i, device in enumerate(usb_devices, 1):
                print(f"  {i}. {device.get('friendly_name')} (PID: {device.get('pid', 'N/A')})")
            
            try:
                selection = int(input("\n  Sanyny giriziň (bolmasa 0): ")) - 1
                if selection == -1: continue
                
                if 0 <= selection < len(usb_devices):
                    device = usb_devices[selection]
                    new_auth = {
                        "vid": device.get("vid", ""),
                        "pid": device.get("pid", ""),
                        "vendor": device.get("vendor", ""),
                        "product": device.get("product", ""),
                        "friendly_name": device.get("friendly_name", "")
                    }
                    
                    # Barada bar-ýok?
                    exists = any(a.get("pid", "").lower() == new_auth["pid"].lower() for a in authorized_list)
                    
                    if not exists:
                        authorized_list.append(new_auth)
                        config_data[bank_name] = authorized_list
                        save_banks_config(config_data)
                        print(f"✅ '{bank_name}' banky üçin rugsat berildi!")
                    else:
                        print("⚠️ Bu PID eýýäm bu banka rugsat berlen!")
                else:
                    print("❌ Nädogry saýlaw")
            except ValueError:
                print("❌ Nädogry maglumat")
                
        elif choice == "4":
            print(f"\n✅ '{bank_name}' banky üçin rugsat berlen USB-ler:")
            print("-"*60)
            if authorized_list:
                for i, auth in enumerate(authorized_list, 1):
                    print(f"  {i}. {auth.get('friendly_name')} (PID: {auth.get('pid', 'N/A')})")
            else:
                print("  Hiç hili rugsat berlen enjamlar ýok")
                
        elif choice == "5":
            if not authorized_list:
                print("Aýyrmak üçin enjamlar ýok")
                continue
                
            print("\n📋 Aýyrmak isleýäniňizi saýlaň:")
            for i, auth in enumerate(authorized_list, 1):
                print(f"  {i}. {auth.get('friendly_name')} (PID: {auth.get('pid', 'N/A')})")
            
            try:
                selection = int(input("\n  Sanyny giriziň (bolmasa 0): ")) - 1
                if selection == -1: continue
                
                if 0 <= selection < len(authorized_list):
                    removed = authorized_list.pop(selection)
                    config_data[bank_name] = authorized_list
                    save_banks_config(config_data)
                    print(f"✅ Aýryldy: {removed.get('friendly_name')}")
                else:
                    print("❌ Nädogry saýlaw")
            except ValueError:
                print("❌ Nädogry maglumat")
                
        elif choice == "6":
            usb_devices = get_usb_devices_from_registry()
            authorized, unauthorized = compare_usb_devices(usb_devices, authorized_list)
            report_path = save_report(bank_name, authorized, unauthorized)
            print(f"✅ Hasabat şol ýere saklandy: {report_path}")
            
        elif choice == "9":
            print(" Başga banka geçilýär...")
            break
            
        elif choice == "0":
            print("👋 Programma ýapylýar...")
            sys.exit(0)
            
        else:
            print("❌ Dogry bolmahan saýlaw")


if __name__ == "__main__":
    try:
        # Programmanyň esasy döwri
        while True:
            selected_bank = select_bank()
            
            if selected_bank:
                # Bank saýlanansoň, onuň öz menýusuna geçýäris
                bank_management_menu(selected_bank)
            else:
                # Nädogrylyk bolsa, täzeden saýlamaga berýäris
                continue
    except Exception as e:
        # Beklenmeyik bir hata bolsa, programmani yapyrmadan görmegi üpjün edýär
        print(f"\n❌ Beklenmeyik bir nädogrylyk boldu: {e}")
        input("Çykmak üçin Enter basyň... ")