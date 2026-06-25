FROM python:3.11-slim

WORKDIR /app

# System deps for pdfplumber's PDF parsing are already covered by the wheels;
# keep the image lean.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Default: prove the constraints, then generate both firms' reports.
CMD ["sh", "-c", "python verify.py && python run.py --config config/firm_A.yaml && python run.py --config config/firm_B.yaml"]
