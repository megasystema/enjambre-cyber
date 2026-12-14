# Ferreteria Norte SRL: accounts and people

> FICTIONAL. Made up for testing the cybersecurity swarm.

## Roles

| Role | What they do with IT | Security training |
|---|---|---|
| Owner | Approves payments, uses the Owner's laptop and email, is web shop admin | None |
| Accountant | Works on the Accounting PC, in the shop and from home over RDP; pays suppliers by bank transfer | None |
| Shop Manager | Uses the POS terminals and the NAS; orders stock from suppliers by email | Basic |
| Cashiers (4) | Use the POS terminals | None |
| Warehouse Clerk | Uses the Warehouse PC | None |
| IT Contractor | Outside IT person, monthly visits, remote help with TeamViewer | Regular |

## Accounts

- **Shared admin account ("admin")**: one local administrator account with the same password on every office
  PC, the POS terminals and the NAS. The password has not changed in four years. The Owner, the Shop Manager
  and the IT Contractor know it.
- **Accountant's RDP account**: logs in to the Accounting PC from home. Password only, no MFA.
- **Web shop admin account**: used by the Owner. Password only, no MFA.
- **Email accounts**: one per person at the Email Provider. No MFA. The Accountant's mailbox receives all
  supplier invoices.
- **Hosting control panel account**: owned by the Owner, password saved in the browser of the Owner's laptop.
- **IT Contractor's TeamViewer access**: unattended access to the Accounting PC and the NAS.

## Vendors

- **Hosting Provider**: hosts the Web server.
- **Email Provider**: hosts office email.
- **Payment Provider**: supplies the card terminal for the shop.
- **IT Contractor**: manages the PCs, NAS and Router.
