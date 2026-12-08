from src.redemption_pipeline import load_redemption_data

if __name__ == "__main__":

    result = load_redemption_data(
        "data/raw/redemptions_sample.json"
    )

    print("Redemption pipeline completed.")

    for key, value in result.items():
        print(f"{key}: {value}")
