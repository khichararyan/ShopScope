"""
ShopScope Railway Database Importer
Automatically imports your complete ShopScope schema, 18 tables, triggers,
and product catalog into your Railway MySQL cloud database.

Usage:
    ./venv/bin/python scripts/import_to_railway.py "mysql://root:password@host:port/railway"
    OR
    ./venv/bin/python scripts/import_to_railway.py --host ... --port ... --user ... --password ... --db ...
"""
import sys
import os
import subprocess
import urllib.parse

def run_import():
    if len(sys.argv) < 2:
        print("=" * 65)
        print(" ShopScope Railway Database Importer")
        print("=" * 65)
        print("Usage:")
        print("  ./venv/bin/python scripts/import_to_railway.py \"<MYSQL_PUBLIC_URL>\"")
        print("Example:")
        print("  ./venv/bin/python scripts/import_to_railway.py \"mysql://root:pass@viaduct.proxy.rlwy.net:12345/railway\"")
        sys.exit(1)

    url_or_host = sys.argv[1].strip()

    if url_or_host.startswith("mysql://") or url_or_host.startswith("mysqlx://"):
        parsed = urllib.parse.urlparse(url_or_host)
        host = parsed.hostname
        port = parsed.port or 3306
        user = parsed.username or 'root'
        password = urllib.parse.unquote(parsed.password or '') if parsed.password else ''
        database = parsed.path.lstrip('/') or 'railway'
    else:
        host = url_or_host
        port = int(sys.argv[2]) if len(sys.argv) > 2 else 3306
        user = sys.argv[3] if len(sys.argv) > 3 else 'root'
        password = sys.argv[4] if len(sys.argv) > 4 else ''
        database = sys.argv[5] if len(sys.argv) > 5 else 'railway'

    dump_path = "/tmp/shopscope_clean_dump.sql"
    mysql_bin = "/usr/local/mysql/bin/mysql"
    if not os.path.exists(mysql_bin):
        mysql_bin = "mysql"

    print("=" * 65)
    print(f" Importing ShopScope to Railway Cloud MySQL...")
    print(f" Target Host: {host}:{port}")
    print(f" Target Database: {database}")
    print("=" * 65)

    cmd = [
        mysql_bin,
        f"-h{host}",
        f"-P{port}",
        f"-u{user}",
        f"-p{password}",
        database
    ]

    try:
        with open(dump_path, 'r', encoding='utf-8') as f:
            proc = subprocess.run(cmd, stdin=f, capture_output=True, text=True)
            if proc.returncode == 0:
                print("\n[SUCCESS] All 18 ShopScope tables, products, categories, and reviews")
                print("have been imported into your Railway cloud database!")
                print("\nNext step: Copy this connection URL into Vercel Environment Variables:")
                print(f"Name:  MYSQL_PUBLIC_URL")
                print(f"Value: {url_or_host}")
            else:
                print(f"\n[ERROR] Import failed with return code {proc.returncode}:")
                print(proc.stderr)
    except Exception as e:
        print(f"\n[ERROR] Exception executing import: {e}")

if __name__ == '__main__':
    run_import()
