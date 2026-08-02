# Usa uma imagem oficial e leve do Python
FROM python:3.11-slim

# Impede a criação de arquivos .pyc e força o log a aparecer no terminal sem atrasos
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# Define o diretório de trabalho na raiz para instalação das dependências
WORKDIR /workspace

# Copia e instala as dependências aproveitando o cache do Docker
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Copia todo o código da pasta app para dentro do container
COPY app/ ./app/

# Entra na pasta da aplicação
WORKDIR /workspace/app

# Expõe a porta 5000
EXPOSE 5000

# Comando para rodar a aplicação em modo produção
# 'main:app' chama o arquivo main.py e a variável 'app = Flask(__name__)'
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "3", "--timeout", "120", "--preload", "main:app"]