from pathlib import Path
import hashlib

from src.ingestion import load_all_member_files
from src.normalization import normalize_member_data
from src.snowflake_loader import load_member_data


def main():
    input_dir = Path("data/raw")

    print("Starting SkyPoints data pipeline...")

    # Stable batch ID: the same source files produce the same ID on rerun.
    digest = hashlib.sha256()
    for filename in ("AUS.xlsx", "USA.xlsx", "IND.xlsx"):
        digest.update((input_dir / filename).read_bytes())
    batch_id = digest.hexdigest()[:32]

    # 1. Read source Excel files
    raw_df = load_all_member_files(input_dir)

    print(f"Raw records loaded: {len(raw_df)}")

    # 2. Normalize and validate records
    valid_df, rejected_df = normalize_member_data(raw_df, batch_id=batch_id)

    print(f"Valid records: {len(valid_df)}")
    print(f"Rejected records: {len(rejected_df)}")

    # 3. Load records into Snowflake
    print("Loading records into Snowflake...")

    results = load_member_data(
        raw_df,
        valid_df,
        rejected_df
    )

    print("\nPipeline completed successfully.")
    print(f"Batch ID: {results['batch_id']}")
    print(f"Raw records inserted: {results['raw']}")
    print(f"Staging records inserted: {results['staging']}")
    print(f"Rejected records inserted: {results['rejected']}")


if __name__ == "__main__":
    main()
