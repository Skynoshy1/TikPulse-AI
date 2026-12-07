import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from app.core.supabase_client import supabase


def main() -> None:
    result = supabase.table("channels").select("*").limit(1).execute()
    print("Supabase connection OK")
    print(result.data)


if __name__ == "__main__":
    main()
