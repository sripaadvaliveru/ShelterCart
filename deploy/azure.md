# ShelterCart student demo on Azure

Use synthetic data only. Anyone with the shared volunteer password can modify demo inventory. The API keeps pending matches in memory, so keep one worker and repeat unfinished searches after a restart.

## VM selection

Check Azure for Students free usage, available sizes, quota and the cost estimate before creating anything. Prefer Standard_B2ats_v2 (AMD x64, 2 vCPU, 1 GiB) in Central India if allowed and included. Use Ubuntu Server 24.04 LTS x64, a managed Standard SSD OS disk and a public IPv4 with a DNS label. Allow TCP 80 and 443 and restrict SSH to your IP with key authentication. Leave 8000 closed. Check disk and IP costs separately. Keep the subscription spending limit and set a small budget alert.

## Build locally

From the repository root with Docker Desktop in Linux x64 mode, create a temporary environment variable for Compose validation. Only the VM needs a real password hash.

~~~powershell
$env:DEMO_HASH = 'build-only'
docker compose build
docker image save -o $env:TEMP/sheltercart.tar sheltercart-api:local sheltercart-web:local
scp $env:TEMP/sheltercart.tar compose.yaml azureuser@YOUR_VM_HOST:
~~~

## Start on Ubuntu

Install [Docker Engine and the Compose plugin](https://docs.docker.com/engine/install/ubuntu/). Verify the DNS name resolves to the VM first. From the SSH user's home directory run

~~~sh
mkdir -p sheltercart
mv compose.yaml sheltercart/
cd sheltercart
sudo docker load -i ../sheltercart.tar
sudo docker run --rm -it sheltercart-web:local caddy hash-password
~~~

Enter a unique password at the prompt. Create .env with mode 600 in this directory. Replace the hostname and paste the entire bcrypt hash between single quotes to preserve dollar signs.

~~~dotenv
SITE=YOUR_VM_HOST
BIND_IP=0.0.0.0
DEMO_HASH='REPLACE_WITH_HASH'
~~~

~~~sh
sudo docker compose up -d --no-build --wait
sudo docker compose ps
curl -I https://YOUR_VM_HOST/
curl -fu volunteer https://YOUR_VM_HOST/api/health
sudo docker stats --no-stream
~~~

Expect 401 without credentials and a healthy response with the password. Test voucher matching, redemption, inventory, all three benchmark series and all six screens. Restart the API and verify redemption history persists. Monitor memory during the first match. If memory is tight, review the price of B2als_v2 (4 GiB) before resizing. Rerun T01â€“T11 before evaluation.

## Storage and updates

The database starts from the bundled catalogue. The named volume lives on the VM disk. Keep the Compose project directory stable and avoid down -v. Before updates or deleting the VM, take a consistent backup and copy it off the VM securely.

~~~sh
umask 077
sudo docker compose exec -T api python -c 'import sqlite3,sys; db=sqlite3.connect("/data/sheltercart.sqlite3"); sys.stdout.buffer.write(db.serialize())' > sheltercart-backup.sqlite3
test -s sheltercart-backup.sqlite3
~~~

Verify a restored copy with SQLite integrity_check. For updates rebuild and transfer both images, load them and repeat the Compose start command. Deallocate idle VMs through Azure and review remaining disk and IP charges.
