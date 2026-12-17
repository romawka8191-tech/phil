# Free Oracle Cloud deployment (paper mode)

This is the zero-monthly-compute-cost target for a continuously running QTI paper engine. It uses Oracle Cloud Infrastructure Always Free Ampere A1 compute where available. Oracle currently documents an Always Free allowance equivalent to 2 OCPUs and 12 GB RAM, subject to home-region capacity and eligibility. Oracle may require a payment card for identity verification; do not upgrade to Pay As You Go for this setup.

Official limits and signup:
- https://www.oracle.com/cloud/free/
- https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm

## 1. Create the free VM

From an iPhone browser:
1. Open https://www.oracle.com/cloud/free/ and create one personal account using accurate details.
2. Select a home region carefully; Always Free compute is provisioned in that home region.
3. In the OCI Console, create an Ubuntu 24.04 ARM64 VM using VM.Standard.A1.Flex.
4. Keep total allocation at or below 2 OCPUs and 12 GB RAM. Choose a small boot volume and ensure the instance/boot volume are marked Always Free eligible.
5. Add your SSH public key at VM creation. Do not share a private key with anyone.
6. Create a public IPv4 address and allow inbound TCP 22 in the subnet security list. Do not expose port 8000; the dashboard is served through an HTTPS tunnel.
7. Do not select paid shapes, paid storage, load balancers, or upgrade the account. If the free A1 shape is out of capacity, try again later or another eligible availability domain in the home region.

## 2. Connect and install

Connect to the VM over SSH from a terminal app on iPhone (for example, an SSH client). Use the Ubuntu username and the SSH key you selected at creation.

Run:

```bash
sudo apt-get update
sudo apt-get install -y git
git clone --depth 1 --branch trader-brain-v1 https://github.com/romawka8191-tech/phil.git
cd phil
sudo bash deploy/oracle/bootstrap.sh
```

The script installs Python dependencies, configures systemd restart-on-failure, stores SQLite and the journal on the VM's boot disk, generates a dashboard token, and starts the paper engine. It also installs Cloudflare Quick Tunnel for HTTPS access without purchasing a domain or creating a Cloudflare account.

## 3. Open the dashboard

Get the temporary HTTPS URL:

```bash
sudo journalctl -u qti-tunnel -n 100 --no-pager
```

Find the `https://....trycloudflare.com` URL and open it on the iPhone. The Quick Tunnel URL is temporary and can change after a restart. The dashboard asks for the token printed at the end of bootstrap; keep it private.

## 4. Verify it is really running

```bash
sudo systemctl status qti
sudo systemctl status qti-tunnel
curl -s http://127.0.0.1:8000/api/worker-health
sudo journalctl -u qti -n 100 --no-pager
```

Do not treat a green web page as proof that the market collector is healthy. Verify `worker_running=true`, no `worker_error`, and fresh Bybit events in the dashboard.

## Cost and limitations

- OCI Always Free compute has a documented monthly allowance; it is not a paid trial credit. Capacity is not guaranteed in every region. Oracle may reclaim an Always Free VM if, across a 7-day period, CPU p95, network utilization, and (for A1) memory utilization are all below 20%. Therefore this is the best no-monthly-fee attempt, not a contractual 24/7 uptime guarantee.
- Oracle signup normally requires a payment card for identity verification. Oracle says a temporary authorization hold may occur; no one should upgrade the account or deploy resources outside the Always Free quota.
- Cloudflare Quick Tunnels are temporary convenience URLs, not a production SLA; URLs can change after restarts.
- This runs a paper simulator only. No Bybit private API key is used and no real order endpoint is present.
- The configured strategy and thresholds are experimental. A passing historical walk-forward filter is not evidence of profitability.
- If Oracle account creation or capacity is unavailable, the fallback is GitHub Actions on a public repository for periodic scans, not a true 24/7 process.
