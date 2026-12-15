

# Instalar linux 

wsl --install -d archlinux
wsl -l -v
wsl --set-default <nombre-exacto-de-tu-arch>

# Instalar adb

- Mover a C:\platform-tools
- Agregar al path de windows

# Link para adb Windows

bash 
sudo ln -s /mnt/c/platform-tools/adb.exe /usr/local/bin/adb
adb version

# Enable ADB

bash enable-adb-win.sh

# Conocer modelo v7 oV8

grep -rn "viomi.vacuum" /etc/

# Restaurar robot / eliminar permanent adb

adb shell
cd /etc/rc.d
ln -s ../init.d/robotManager S90robotManager



# Instalando Valetudo

## Preparacion archlinux

pacman -Syu
pacman -S --needed which wget gawk openssh coreutils

### En caso de fallo pacman

pacman-key --init
pacman-key --populate archlinux
pacman -Syu

### Check

which adb wget ssh ssh-keygen sha256sum awk

## Obtener device.token

cat /etc/miio/device.token

wwEdQLHcscphLSSL

ssh vacuum "hexdump -ve '1/1 \"%.2x\"' /etc/miio/device.token; echo"

77774564514c4863736370684c53534c 0a

### Buscar 

grep -rn "device.token" /


## dropbear ssh

Solución (dentro de linux)
Comprueba que la clave existe y créala si no:
bash
ls ~/.ssh/id_rsa.pub || ssh-keygen -t rsa -f ~/.ssh/id_rsa
Cópiala a la carpeta de Windows y súbela desde ahí:
bash
cd /mnt/c/viomi-root
cp ~/.ssh/id_rsa.pub .
adb push id_rsa.pub /etc/dropbear/authorized_keys
adb shell chmod 0600 /etc/dropbear/authorized_keys
Reinicia Dropbear y verifica que escucha:
bash
adb shell /etc/init.d/dropbear restart
adb shell "ps | grep [d]ropbear"
adb shell ifconfig wlan0



## Depurar conexion

### depurador

adb shell "dropbear -F -E -p 2222 -r /etc/dropbear/dropbear_rsa_host_key"

### Otra ventana
ssh -p 2222 -o KexAlgorithms=diffie-hellman-group14-sha1 \
  -o HostKeyAlgorithms=ssh-rsa -o PubkeyAcceptedAlgorithms=ssh-rsa \
  -o Ciphers=aes128-ctr -o MACs=hmac-sha1 root@192.168.1.140


### ssh host

nano ~/.ssh/config

Host vacuum
  Hostname 192.168.1.140
  User root
  IdentityFile ~/.ssh/id_rsa
  KexAlgorithms diffie-hellman-group14-sha1
  HostKeyAlgorithms ssh-rsa
  PubkeyAcceptedAlgorithms ssh-rsa
  Ciphers aes128-ctr
  MACs hmac-sha1
  StrictHostKeyChecking accept-new


### change passwd

passwd 
gyufg6456RUYGjgfR4569tfgfthgfYT35Tytfrmpoieaq12345678IGdfgh



https://github.com/rumpeltux/viomi-rooting/


## UPDATE

wget "https://github.com/Hypfer/Valetudo/releases/latest/download/valetudo-armv7.upx" -O valetudo-new
sha256sum valetudo-new    # compáralo con el de la página de la release

ssh vacuum "/etc/init.d/valetudo stop; cp /mnt/UDISK/valetudo /mnt/UDISK/valetudo.old; cp /mnt/UDISK/valetudo_config.json /mnt/UDISK/valetudo_config.json.old"
ssh vacuum "cat > /mnt/UDISK/valetudo; chmod 755 /mnt/UDISK/valetudo" < valetudo-new
ssh vacuum "/etc/init.d/valetudo start"



### ssh config in linux host

nano ~/.ssh/config

## WIFI config in Robot Tina Linux

vim /etc/wifi/wpa_supplicant.conf
```
ctrl_interface=/etc/wifi/sockets
update_config=1

network={
        ssid="Galaxy-A54"
        scan_ssid=1
        psk="sacatelospedos"
        key_mgmt=WPA-PSK
        priority=1
}

network={
  ...
}
```

