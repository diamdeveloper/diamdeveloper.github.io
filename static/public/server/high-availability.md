# diamOS™ Server — high availability

`diamos-role apply ha` — keepalived (VRRP) + haproxy. The pair
that covers both halves: floating IPs *and* load balancing.

## Patterns that work out of the box

**Failover IP for a service.** Two nodes, one virtual IP —
clients hit the VIP, VRRP moves it when a node dies:

```
# /etc/keepalived/keepalived.conf (primary)
vrrp_instance VI_1 {
    state MASTER
    interface eth0
    virtual_router_id 51
    priority 101
    virtual_ipaddress { 192.168.1.50/24 }
}
```

(Backup node: `state BACKUP`, `priority 100`.)

**Load-balanced service.** haproxy fronts N real backends —
the Console itself is a fine candidate:

```
frontend console
    bind :9090
    default_backend consoles
backend consoles
    balance roundrobin
    server s1 10.0.0.11:9090 check ssl verify none
    server s2 10.0.0.12:9090 check ssl verify none
```

## Replicated storage behind it

`drbd` mirrors a block device between two nodes — pair it with
keepalived and a shared IP for failover file/DB storage without
a SAN. `glusterfs` scales beyond two nodes instead.

## Monitoring the cluster

node-exporter runs on every node (preinstalled). Point the
`monitoring-server` role's Prometheus at both VIP members and
alert on `up` — that's the whole cluster-watch loop.
