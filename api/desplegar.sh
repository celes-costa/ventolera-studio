#!/usr/bin/env bash
# Despliega la API en Lambda desde AWS CloudShell (Oregón).
#
#   bash api/desplegar.sh <bucket> [dominio-del-frontal]
#
# 1. Descarga las dependencias ya compiladas para Lambda (Linux x86_64,
#    Python 3.14), aunque CloudShell tenga otra versión de Python.
# 2. Copia el código de api/ y ventolera/ al paquete.
# 3. Lanza AWS SAM, que crea o actualiza la función, su URL y su rol.
#
# La clave de los tokens se genera la primera vez y se guarda en
# ~/.ventolera_jwt (solo la lee tu usuario de CloudShell). No va a GitHub.
set -euo pipefail

BUCKET="${1:?Uso: bash api/desplegar.sh <bucket> [dominio-del-frontal]}"
ORIGEN="${2:-*}"
RAIZ="$(cd "$(dirname "$0")/.." && pwd)"
PAQUETE="$RAIZ/.paquete-api"
SECRETO_FICHERO="$HOME/.ventolera_jwt"

if [ "${AWS_REGION:-}" != "us-west-2" ]; then
  echo "Abre CloudShell en Oregón (us-west-2) antes de desplegar." >&2
  exit 1
fi

if [ ! -s "$SECRETO_FICHERO" ]; then
  (umask 077 && openssl rand -hex 32 > "$SECRETO_FICHERO")
  echo "Clave de tokens nueva guardada en $SECRETO_FICHERO"
fi

echo "== Preparando el paquete"
rm -rf "$PAQUETE"
mkdir -p "$PAQUETE"
# pip reciente en un entorno aparte: el de CloudShell puede ser antiguo.
python3 -m venv /tmp/ventolera-pip
/tmp/ventolera-pip/bin/pip install --quiet --upgrade pip
/tmp/ventolera-pip/bin/pip install --quiet \
  --platform manylinux2014_x86_64 --platform manylinux_2_28_x86_64 \
  --implementation cp --python-version 3.14 --only-binary=:all: \
  --target "$PAQUETE" -r "$RAIZ/api/requirements.txt"
cp -r "$RAIZ/ventolera" "$RAIZ/api" "$PAQUETE/"
find "$PAQUETE" -name "__pycache__" -type d -prune -exec rm -rf {} +

echo "== Desplegando con SAM"
cd "$RAIZ/api"
sam deploy \
  --template-file template.yaml \
  --stack-name ventolera-api \
  --region us-west-2 \
  --resolve-s3 \
  --capabilities CAPABILITY_IAM \
  --no-confirm-changeset \
  --no-fail-on-empty-changeset \
  --parameter-overrides \
    "Bucket=$BUCKET" \
    "JwtSecreto=$(cat "$SECRETO_FICHERO")" \
    "OrigenWeb=$ORIGEN"

echo
echo "== URL de la API:"
aws cloudformation describe-stacks --stack-name ventolera-api --region us-west-2 \
  --query "Stacks[0].Outputs[?OutputKey=='UrlApi'].OutputValue" --output text
