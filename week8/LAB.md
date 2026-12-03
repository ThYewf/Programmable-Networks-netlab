# WIC2005 Week 8 — YANG Lab

Student ID suffix: 5879
IPv4 block: 10.79.0.0/16
IPv6 block: fd00:5879::/32

## Environment

- Docker image: python:3.12
- Container: yanglab
- pyang: 2.7.1
- yanglint: 3.12.2

## Step 1 — Reading a real model

The ietf-interfaces module describes interface
configuration and operational state.

The interface list is keyed by name. Configuration
nodes include name, description, type and enabled.
Operational nodes include oper-status and statistics.

## Step 2 — Augmentation and paths

The ietf-ip module augments ietf-interfaces with
IPv4 and IPv6 data.

Data path:

/interfaces/interface[name='eth1']/ipv4/address[ip='10.79.1.1']/prefix-length

RESTCONF URL:

/restconf/data/ietf-interfaces:interfaces/interface=eth1/ietf-ip:ipv4/address=10.79.1.1/prefix-length

## Step 3 — Interface validation

The original configuration passed validation.

Four invalid configurations were rejected:

- IPv4 address 10.79.1.300: invalid IPv4 address.
- Missing interface name: missing list key.
- Prefix length 33: outside the allowed range.
- iana-if-type:ethernet: identity does not exist.

## Step 4 — VLAN validation

The supplied vlans-good.json passed validation.

The invalid files were rejected by these statements
in example-vlans.yang:

| File | Constraint | Line |
| --- | --- | --- |
| vlans-bad-range.json | range | 16 |
| vlans-bad-name.json | pattern | 34 |
| vlans-bad-voice.json | must | 25 |
| vlans-bad-port.json | leafref | 71-72 |

## Step 5 — Wi-Fi module

Created example-wifi.yang with SSID keys, VLAN
references, security modes, passphrase constraints,
frequency bands, hidden settings and read-only
client counts.

pyang --strict accepted the module.

- wifi-good.json: accepted.
- wifi-bad-1.json: rejected by the must constraint.
- wifi-bad-2.json: rejected by the leafref constraint.

## Step 6 — Configuration and state

vlans-state.json was rejected in configuration mode
because member-count and oper-status are state nodes.
It passed full-data validation.

interfaces.json failed full-data validation because
mandatory operational information was missing.

wifi-clients.json was rejected in configuration mode
but accepted as full device data.

## Step 7 — Model versioning

Added an optional max-clients leaf in revision 2.

The compatibility checker accepted the update, and
the original Wi-Fi configuration remained valid.

Breaking change experiments:

| Change | pyang result |
| --- | --- |
| Make passphrase mandatory | Rejected |
| Remove hidden | Rejected |
| Narrow passphrase length to 12-63 | Accepted |

The final change is incompatible even though pyang
did not detect it.

## Wrap-up questions

### 1. Why identityref instead of enumeration?

An identityref allows interface types to be defined
in other modules. IANA can introduce additional
interface identities without modifying the original
ietf-interfaces module. An enumeration would require
changing the original list of allowed values.

### 2. Why use a separate augmentation?

Not every interface needs IP configuration.
Augmentation separates the general interface model
from IP-specific configuration and allows the IP
module to evolve independently.

### 3. Why does interfaces.json fail full-data validation?

It lacks mandatory operational information such as
admin-status, oper-status, if-index and the
statistics discontinuity-time. The network device
supplies these values. They are not user configuration.

### 4. What do pyang and yanglint check?

pyang checks the YANG schema itself, including
syntax, statement validity, types and references.

yanglint additionally checks actual data against
the schema, detecting invalid values, missing keys
and violations of constraints such as must and
leafref.

pyang cannot identify those particular data errors
without the actual configuration instances.

### 5. Which breaking change was missed?

pyang did not detect narrowing the passphrase
length from 8-63 to 12-63.

This rejects previously valid configurations with
passphrases of 8-11 characters.

Regression testing with yanglint and previously
valid configuration data would detect the problem.

## Evidence

Terminal outputs are stored in evidence/lab-step*.txt.

## AI use

ChatGPT assisted with explaining lecture concepts,
writing the Wi-Fi YANG module, generating validation
tests, interpreting terminal results and drafting
these lab notes. The commands and validation
experiments were executed on my Linux lab server.
