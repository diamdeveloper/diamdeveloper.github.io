# diamOS™ Server — monitoring

Every node already exports metrics. The question is who scrapes
them and who gets paged.

## On every host (preinstalled)

- **prometheus-node-exporter** — enabled, serving :9100 behind
  ufw; open it per-subnet when you build a Prometheus
- **sysstat** — historical CPU/IO via `sar`
- **smartd** — disk health events to the journal
- **zfs-zed** — pool faults to syslog
- **Console** — live gauges are already there for eyeball checks

## Central monitoring — pick one

| Role | You get |
|---|---|
| `monitoring-server` | Prometheus + Alertmanager — the modern stack |
| `zabbix` | Zabbix suite — role prints official-repo install steps |
| `icinga` | Icinga2 + Nagios plugins — classic checks |
| `snmp` | Agent only — lets existing monitors poll us |
| `log-server` | systemd-journal-remote — central log sink |

Prometheus scrape target for the fleet:

```yaml
- job_name: diamos-nodes
  static_configs:
    - targets: ['10.0.0.11:9100', '10.0.0.12:9100']
```

## Role health from cron/monitoring

`diamos-role check <role>` exits non-zero when a role's services
die or its ports stop listening — a ready-made check command for
whatever monitoring you run:

```
*/5 * * * * root diamos-role check hypervisor || logger -t check "hypervisor degraded"
```

## Console audit trail

Admin actions through the Console are already in the journal:
`journalctl -t diamdash`.
