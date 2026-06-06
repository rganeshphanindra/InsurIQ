import sys, os

base = r"C:\Users\rgane\OneDrive\Desktop\Projects\InsurIQ"
sys.path.insert(0, base)

print("Folder contents:", os.listdir(base))
print("Data folder contents:", os.listdir(os.path.join(base, "Data")))

from Data.db import get_kpi_summary
kpi = get_kpi_summary()
for k, v in kpi.items():
    print(f"  {k}: {v}")