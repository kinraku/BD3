# базовый образ
FROM ubuntu:26.10

# отключаем запросы подтверждения действий во время выполнения последующих команд
ENV DEBIAN_FRONTEND=noninteractive

# устанавливаем python
RUN apt-get update && apt-get install -y python3-full python3-pip curl

WORKDIR /work

COPY requirements.txt /work/
RUN pip3 install --no-cache-dir -r requirements.txt --break-system-packages

COPY . /work/

CMD ["python3", "app.py"]
