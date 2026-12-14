# Ferreteria Norte SRL: IT overview

> FICTIONAL. Ferreteria Norte SRL, its people, systems and domain are made up for testing the
> cybersecurity swarm. Any resemblance to a real business is accidental.

Ferreteria Norte SRL is a hardware store with 14 employees, one shop and a small warehouse. It sells in the
shop and through a web shop. The Owner manages the business; IT is handled by an outside IT Contractor who
visits once a month.

## Network

- The shop has one internet connection with a single Router. The Router's firewall blocks incoming traffic,
  except one port forward: Remote Desktop (RDP, port 3389) to the Accounting PC, so the Accountant can work
  from home.
- All office PCs, the two POS terminals, the NAS and the Owner's laptop are on the same Office LAN.
- The Guest Wi-Fi for customers is not separated: it is the same network as the Office LAN.
- The Router's admin page still uses the factory password.

## Devices (assets)

| Asset | Details |
|---|---|
| Accounting PC | Windows 10, no longer receives updates. Runs the accounting software. Reachable from the internet through RDP. Critical. |
| POS terminals (2) | Windows 10 IoT, cash registers in the shop. Card payments go through the payment terminal of the Payment Provider. High. |
| NAS | Network storage box in the back office. Holds the shared folders and the nightly backups. High. |
| Owner's laptop | Windows 11, used at home and in the shop. Medium. |
| Warehouse PC | Old Windows 7 PC used for stock counts. Medium. |
| Web server | A rented virtual server at the Hosting Provider. Runs the web shop. High. |

## Services

- **Web shop**: WordPress with WooCommerce on the Web server, open to the internet over HTTPS. The
  "Quick Quote" plugin is two years out of date and has a known SQL injection flaw. The web shop admin page is
  open to the internet and protected only by a password.
- **Remote Desktop (RDP)** on the Accounting PC, open to the internet, password login, no MFA.
- **Office email**: hosted email at the Email Provider, used by all staff. MFA is not turned on.
- **Accounting software**: desktop program on the Accounting PC.

## Data

| Data store | Where | Sensitivity |
|---|---|---|
| Customer orders database | Web server (MySQL) | Confidential: names, addresses, phone numbers, order history |
| Accounting data | Accounting PC | Restricted: invoices, bank details, tax records |
| Payroll spreadsheet | NAS shared folder | Restricted: salaries and ID numbers of staff |
| Supplier price lists | NAS shared folder | Internal |
| Nightly backups | NAS, same box as the data | Internal copy of everything above |

Card numbers are never stored by the store: the Payment Provider's terminal handles them.
