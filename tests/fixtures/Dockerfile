FROM python:3.9
RUN curl -sSL https://get.example.com/install.sh | sh
RUN rm -rf /app/cache
ENV API_KEY=AKIAIOSFODNN7EXAMPLE
USER root
CMD ["python", "app.py"]
