#!/usr/bin/env bash
# =============================================================================
# build_appimage.sh — MarinovBackupSaveUtility AppImage builder
#
# Uso:
#   chmod +x build_appimage.sh
#   ./build_appimage.sh
#
# Pré-requisitos:
#   - appimagetool (x86_64) na mesma pasta ou no PATH
#   - python3 + pip3
#     IMPORTANTE: gere o AppImage com a MESMA versão menor do Python do
#     sistema alvo (ex.: cp314). PyQt6 e evdev-binary têm extensões C
#     atreladas à versão do CPython — um AppImage gerado com 3.14 não
#     roda num sistema cujo python3 seja 3.12.
#   - Um ícone chamado marinovbackupsaveutility.png (256x256) na mesma pasta
#
# Observações:
#   - Não há GTK/GI aqui: a interface é PyQt6. As libs Qt6 já vêm dentro
#     do wheel do PyQt6 e são empacotadas automaticamente.
#   - Se no alvo aparecer "could not load the Qt platform plugin xcb",
#     instale libxcb-cursor (Fedora: sudo dnf install xcb-util-cursor).
# =============================================================================
set -e

APP_ID="com.marinov.backupsaveutility"
APP_NAME="MarinovBackupSaveUtility"
APP_VERSION="1.1.0"
APPDIR="$(pwd)/AppDir"
APP_BASE="$APPDIR/usr/share/${APP_ID}"

# -----------------------------------------------------------------------------
# 0. Sanidade: precisa rodar na raiz do projeto
# -----------------------------------------------------------------------------
if [ ! -f "main.py" ]; then
    echo "ERRO: execute este script na raiz do projeto (pasta que contém main.py)."
    exit 1
fi

echo "=== Limpando estruturas antigas... ==="
rm -rf "$APPDIR"

# -----------------------------------------------------------------------------
# 1. Cria a árvore de diretórios interna
# -----------------------------------------------------------------------------
mkdir -p "$APP_BASE"
mkdir -p "$APPDIR/usr/share/applications"
mkdir -p "$APPDIR/usr/share/icons/hicolor/256x256/apps"

# -----------------------------------------------------------------------------
# 2. Copia o código-fonte da aplicação
#    Mantém a estrutura de pacotes: ui/, logic/, utils/ e assets/
# -----------------------------------------------------------------------------
echo "=== Empacotando código do ${APP_NAME}... ==="
cp main.py "$APP_BASE/"
cp -r ui logic utils assets "$APP_BASE/"

# Remove __pycache__ para manter o pacote limpo
find "$APP_BASE" -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true

# -----------------------------------------------------------------------------
# 3. Instala as dependências Python dentro do AppDir
#    - PyQt6      → já traz as bibliotecas Qt6 dentro do wheel
#    - evdev-binary → evdev pré-compilado (não exige kernel-headers)
# -----------------------------------------------------------------------------
echo "=== Instalando dependências (PyQt6 + evdev-binary)... ==="
mkdir -p "$APP_BASE/site-packages"
python3 -m pip install \
    --target="$APP_BASE/site-packages" \
    --ignore-installed \
    "PyQt6>=6.6" \
    "evdev-binary"

# -----------------------------------------------------------------------------
# 4. Ícone e arquivo .desktop
# -----------------------------------------------------------------------------
echo "=== Configurando ícone e atalho desktop... ==="

if [ -f "marinovbackupsaveutility.png" ]; then
    cp marinovbackupsaveutility.png "$APPDIR/usr/share/icons/hicolor/256x256/apps/${APP_ID}.png"
    cp marinovbackupsaveutility.png "$APPDIR/${APP_ID}.png"
    cp marinovbackupsaveutility.png "$APPDIR/.DirIcon"
else
    echo "  AVISO: marinovbackupsaveutility.png não encontrado. Coloque um PNG 256x256"
    echo "         com esse nome na pasta antes de gerar o AppImage definitivo."
    # Cria um PNG mínimo de 1x1 pixel (azul PS) como placeholder para não quebrar o build
    python3 -c "
import struct, zlib
def png1x1(r,g,b):
    def chunk(name,data):
        c=struct.pack('>I',len(data))+name+data
        return c+struct.pack('>I',zlib.crc32(c[4:])&0xffffffff)
    raw=b'\x00'+bytes([r,g,b,255])
    return (b'\x89PNG\r\n\x1a\n'
            +chunk(b'IHDR',struct.pack('>IIBBBBB',1,1,8,2,0,0,0))
            +chunk(b'IDAT',zlib.compress(raw))
            +chunk(b'IEND',b''))
open('/tmp/_icon.png','wb').write(png1x1(0,112,209))
"
    cp /tmp/_icon.png "$APPDIR/usr/share/icons/hicolor/256x256/apps/${APP_ID}.png"
    cp /tmp/_icon.png "$APPDIR/${APP_ID}.png"
    cp /tmp/_icon.png "$APPDIR/.DirIcon"
fi

cat > "$APPDIR/usr/share/applications/${APP_ID}.desktop" <<EOF
[Desktop Entry]
Name=Marinov Backup Save Utility
Comment=Backup e restauração de saves de jogos
Exec=marinovbackupsaveutility
Icon=${APP_ID}
Type=Application
Categories=Game;Utility;
StartupWMClass=${APP_NAME}
EOF

ln -sf "usr/share/applications/${APP_ID}.desktop" "$APPDIR/${APP_ID}.desktop"

# -----------------------------------------------------------------------------
# 5. AppRun — ponto de entrada do AppImage
# -----------------------------------------------------------------------------
cat > "$APPDIR/AppRun" << 'EOF'
#!/usr/bin/env bash
# Descobre o diretório de montagem em tempo de execução
export APPDIR="$(dirname "$(readlink -f "$0")")"

APP_BASE="$APPDIR/usr/share/com.marinov.backupsaveutility"

# Python encontra os módulos da aplicação e as dependências empacotadas
export PYTHONPATH="$APP_BASE:$APP_BASE/site-packages:$PYTHONPATH"

# Qt: plugins (xcb/wayland) e bibliotecas que viajam dentro do wheel do PyQt6
export QT_PLUGIN_PATH="$APP_BASE/site-packages/PyQt6/Qt6/plugins:$QT_PLUGIN_PATH"
export LD_LIBRARY_PATH="$APP_BASE/site-packages/PyQt6/Qt6/lib:$LD_LIBRARY_PATH"

export XDG_DATA_DIRS="$APPDIR/usr/share:${XDG_DATA_DIRS:-/usr/local/share:/usr/share}"

# Garante caminhos relativos corretos (assets/, etc.)
cd "$APP_BASE"

# Usa o python3 nativo do sistema do usuário
exec python3 "$APP_BASE/main.py" "$@"
EOF

chmod +x "$APPDIR/AppRun"

echo "=== AppDir montado com sucesso! ==="
echo ""

# -----------------------------------------------------------------------------
# 6. Gera o AppImage com appimagetool
# -----------------------------------------------------------------------------
OUTPUT="${APP_NAME}-${APP_VERSION}-x86_64.AppImage"

if command -v appimagetool &>/dev/null; then
    TOOL="appimagetool"
elif [ -f "./appimagetool" ]; then
    TOOL="./appimagetool"
else
    echo "ERRO: appimagetool não encontrado."
    echo "Baixe em: https://github.com/AppImage/AppImageKit/releases"
    echo "Coloque na mesma pasta e torne executável: chmod +x appimagetool"
    exit 1
fi

echo "=== Gerando ${OUTPUT}... ==="
ARCH=x86_64 "$TOOL" --no-appstream AppDir "$OUTPUT"

echo ""
echo "=== AppImage gerada: ${OUTPUT} ==="
echo "    Teste com: ./${OUTPUT}"
echo ""
echo "Lembrete: para suporte a controle, o usuário precisa estar no grupo 'input':"
echo "    sudo usermod -aG input \$USER   (depois faça logout/login)"