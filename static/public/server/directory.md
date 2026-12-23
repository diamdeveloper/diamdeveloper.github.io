# diamOS™ Server — directory services

Two directions: **join** an existing domain, or **be** the domain.

## Join Active Directory

realmd + sssd + adcli are preinstalled — the first-boot wizard
offers the join interactively, or:

```
realm discover corp.example.com
realm join -U Administrator corp.example.com
```

After the join, domain users can log in over SSH and into the
diamOS™ Console (PAM → sssd). `oddjob-mkhomedir` creates home
directories on first login.

Useful checks:

```
realm list                    # what we're joined to
id user@corp.example.com      # sssd resolving domain users
klist                         # your kerberos ticket
```

Leave: `realm leave corp.example.com`.

## Be the domain controller

`diamos-role apply directory-controller` installs Samba AD DC —
a Windows domain controller running on diamOS. Then:

```
samba-tool domain provision --use-rfc2307 --interactive
systemctl enable --now samba-ad-dc
```

Conflicts are enforced for you: the DC owns DNS (53) and LDAP
(389), so `diamos-role` refuses `dns` and `ldap` while it's
installed — the DC provides both internally.

Windows machines join it like any AD domain. Group policy,
machine accounts, kerberos — the works. `samba-tool` is the
management entry point; RSAT works from a Windows client.

## Lightweight directory (no AD)

`diamos-role apply ldap` installs OpenLDAP for apps that just
need an LDAP tree (git, Jenkins, mail auth). It's the answer
when a full domain is overkill — and it conflicts with the DC
role for the same port reason.
