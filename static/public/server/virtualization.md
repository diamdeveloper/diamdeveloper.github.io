# diamOS™ Server — virtualization

`diamos-role apply hypervisor` — the Hyper-V answer. KVM, libvirt,
virtinst, OVMF (UEFI guests), libguestfs tools.

## Verify

```
virt-host-validate        # should pass all checks
systemctl status libvirtd
```

Your user needs the `libvirt` group for non-root virsh:
`usermod -aG libvirt you` (re-login).

## First VM

```
virt-install --name test \
    --memory 4096 --vcpus 2 \
    --disk size=40 \
    --cdrom /srv/iso/diamos-server-2027-amd64.iso \
    --os-variant ubuntu24.04 \
    --graphics none --console pty
```

UEFI guest: add `--boot uefi` (OVMF ships in the role).

## Day two

```
virsh list --all          # inventory
virsh console test        # serial console (Ctrl-] exits)
virsh start|shutdown|destroy test
virsh autostart test
virt-manager              # desktop GUI over SSH X forwarding
```

## Networking

Default NAT works out of the box. For bridged (VMs as LAN
citizens): create a bridge in netplan, then
`virt-install … --network bridge=br0`.

## Notes

- Nested virtualization: works if the host CPU/VM exposes vmx/svm.
- The Console's Processes/Storage views see libvirt's qemu
  processes and the default storage pool under
  /var/lib/libvirt/images.
- Cockpit-style VM management in diamOS™ Console is a roadmap
  item (`docs/internal/notes/pending-issues.md`).
