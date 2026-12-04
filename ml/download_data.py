from ucimlrepo import fetch_ucirepo  # type: ignore[import-not-found]
from pathlib import Path

# Define the dataset storage location
DATA_DIR = Path("data/raw")
DATA_DIR.mkdir(parents=True, exist_ok=True)

# Fetch the dataset from UCI
dataset = fetch_ucirepo(id=601)

# Retrieve the original dataset
df = dataset.data.original

# Save the dataset as a CSV file
file_path = DATA_DIR / "ai4i2020.csv"
df.to_csv(file_path, index=False)

# Display dataset information
print("Dataset downloaded successfully!")
print(f"Saved to: {file_path}")
print(f"Dataset shape: {df.shape}")

print("\nColumn names:")
print(df.columns.tolist())

print("\nFirst five records:")
print(df.head())