#!/bin/sh
# エミュレーターの試験（tests/test_emu.py）に使うものを ~/rigclock-emu に用意する。Linux x86_64 か WSL の Ubuntu で使う。
# 管理者の権限は要らない。すでにあるものは取り直さず、中身だけ確かめる。
set -e
D=${RIGCLOCK_EMU:-$HOME/rigclock-emu}
V=1.6.0
N=esp-emu-$V-x86_64-unknown-linux-gnu

get() {   # 置き場所、URL、SHA-256
    [ -f "$1" ] || curl -fsSL -o "$1" "$2"
    echo "$3  $1" | sha256sum -c -
}

mkdir -p "$D/esp-emu" "$D/mpy-c3" "$D/mpy-unix"
get "$D/esp-emu/$N.tar.gz" "https://github.com/espressif/esp-emulator/releases/download/v$V/$N.tar.gz" \
    702c6b3e10eeca2634c4a760cb7f03997a47cbf30c58fc155c95f7b610402dec
tar xzf "$D/esp-emu/$N.tar.gz" -C "$D/esp-emu"
# micropython.org には照合用の値が見当たらないので、2026年12月28日に取ったものの値と比べる
get "$D/mpy-c3/c3.bin" https://micropython.org/resources/firmware/ESP32_GENERIC_C3-20260824-v1.29.0.bin \
    bf72ed9eb88ad3a8f49d02c3d371f9ea34c90a8a303aeb9e324d8efd4a2a655a

# PC 用の MicroPython（tests/mpy_check.py に使う）。Ubuntu の配布物を、システムに入れずに広げる
cd "$D/mpy-unix"
if [ ! -x mpy ]; then
    apt-get download micropython libmbedcrypto7t64 libmbedtls14t64 libmbedx509-1t64 libffi8
    for d in *.deb; do dpkg -x "$d" root; done
    cat > mpy <<'S'
#!/bin/sh
R=$(dirname "$(readlink -f "$0")")/root
LD_LIBRARY_PATH=$R/usr/lib/x86_64-linux-gnu:$R/lib/x86_64-linux-gnu exec "$R/usr/bin/micropython" "$@"
S
    chmod +x mpy
fi
./mpy -c 'import sys; print("micropython", sys.version)'
echo "用意できました: $D"
