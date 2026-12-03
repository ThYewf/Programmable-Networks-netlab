# Week 8 Assignment — Give your intent a schema

Student ID (last 4 digits): 5879
Network: 10.79.0.0/16

## G1 - YANG Model

The network intent from Week 7 contains six VLANs
and six ACL entries for a small campus network.

| VLAN | Name | Subnet |
| --- | --- | --- |
| 10 | students | 10.79.10.0/24 |
| 20 | servers | 10.79.20.0/24 |
| 30 | guests | 10.79.30.0/24 |
| 40 | staff | 10.79.40.0/24 |
| 50 | iot | 10.79.50.0/24 |
| 60 | management | 10.79.60.0/24 |

The rules are defined in `wic2005-intent.yang`:

- VLAN IDs must be unique and between 2 and 4094.
- VLAN names must contain 1-32 allowed characters.
- At least six VLANs and four ACL entries are required.
- ACL descriptions must be unique.
- Source and destination prefixes must belong to 10.79.0.0/16.
- There must be at least one permit, one deny and one ACL with a port.
- Ports are limited to 1-65535 and are only allowed for TCP or UDP.

I used `inet:ipv4-prefix` from `ietf-inet-types`
and added a pattern to restrict the addresses
to my assigned network.

## G2 - Validation Gate

`validate.py` converts the YAML into RFC 7951 JSON
and passes it to yanglint. The validation rules
are kept in the YANG model rather than Python.

`sync.py` validates the intent before authentication
or any API request. If validation fails, it prints
the error and exits with code 1.

The synchronisation results were:

| Operation | Planned changes | Total API writes |
| --- | ---: | ---: |
| Dry run | 12 | 0 |
| First apply | 12 | 12 |
| Second apply | 0 | 12 |

VLAN 1 was preserved, VLAN 99 was removed,
and the API converged to the desired configuration.

One issue encountered during testing was HTTP 400
after retrying a rate-limited request. The server
appeared to leave the previous request body unread
on the connection.

Adding `Connection: close` to the HTTP session
resolved the issue. The next execution completed
the remaining changes without duplicating the
operations that had already succeeded.

Evidence: [sync.txt](evidence/sync.txt)

## G3 - Tests

There are 20 invalid intent files and one valid
intent file in the tests directory.

The tests cover invalid VLAN IDs, duplicate keys,
missing fields, minimum list sizes, invalid names,
foreign IP addresses and ACL constraints.

The supplied test runner reported:

    All tests behaved as expected.

I also ran an invalid intent through sync.py
with and without API credentials. Both returned
exit code 1 before producing a synchronisation plan.

Evidence:
- [tests.txt](evidence/tests.txt)
- [gate.txt](evidence/gate.txt)

## G4 - Model Revision

The original model is saved in the `old/` directory.

In revision 2, I added an optional boolean leaf
called `log` to each ACL entry.

Pyang accepted the update as backward compatible,
and the existing intent still passed validation.

For the breaking change experiment, I removed
the default value of `protocol` and made it
mandatory in a separate scratch model.

Pyang detected both incompatible changes.
The submitted model keeps the compatible revision.

Evidence: [update.txt](evidence/update.txt)

## G5 - Questions

### 1. Host bits in an IP prefix

I tested the prefix `10.79.40.5/24`.

Yanglint accepted it, but the API returned HTTP 422.

Although the prefix has a valid format and belongs
to my assigned network, it is not a network address
because the host bits are not zero.

The API checks this using Python's ipaddress library
with strict=True. My YANG pattern only checks the
format, address block and prefix length.

This shows that schema validation does not
necessarily catch every semantic error.

Evidence: [host-bits.txt](evidence/host-bits.txt)

### 2. A shared model for the whole class

Currently, my model hardcodes 10.79.0.0/16.

Instead of maintaining a separate model for each
student, the assigned network could be stored in
another leaf and referenced using a must expression.

Since everyone uses a /16 block, XPath string
functions could compare the first two octets.

For more complex subnet allocations, using an IP
address library would be more practical.

The assigned block should come from a trusted source.

### 3. Configuration and operational state

Examples of config false data from the Week 7 API:

- Device OS version as reported by the API.
- Server-generated ACL entry IDs.
- Audit log and write count.

These describe the current or system-generated
state rather than the intended configuration.

### 4. A YANG-aware HTTP 422 response

The current API returns an error message describing
the rejected request.

A YANG-aware API could also return the exact data
path and the constraint that failed.

For example, an invalid VLAN ID produces an error
at `/wic2005-intent:intent/vlans/id`.

This would make debugging easier, especially when
a configuration contains many VLANs and ACL entries.

### 5. Breaking changes

Making protocol mandatory breaks existing clients
that rely on its default value of any.

Previously valid intent files without a protocol
would no longer pass validation.

Adding the optional log leaf is different because
existing files do not need to include it.

The log leaf is only a schema extension in this
assignment. The simulated API does not implement
ACL logging.

### 6. Measured round-trip time

RTT is operational state because it is measured
from the network rather than configured by the user.

A possible YANG representation is:

```yang
leaf rtt-ms {
  config false;
  type decimal64 {
    fraction-digits 3;
  }
  units "milliseconds";
}
```

It belongs in the operational datastore, not the
candidate or running configuration.

## Running the assignment

Tested using Python 3.12, pyang 2.7.1,
yanglint 3.12.2, PyYAML and requests.

Run the following inside the yanglab container:

```bash
python3 validate.py intent.yaml
python3 validate.py intent.yaml --emit-json intent.json
sh run_tests.sh
```

With the lab API running and LAB_USERNAME and
LAB_PASSWORD set:

```bash
python3 sync.py intent.yaml --dry-run
python3 sync.py intent.yaml
```

Running the last command again should produce
zero planned changes once the API has converged.

The Week 8 lab exercises are documented in
[LAB.md](LAB.md).

## AI Declaration. 

ChatGPT was used to explain the Week 7 and Week 8
lecture concepts, guide the Docker environment
setup, as well the YANG models, validation and 
synchronisation scripts, design test cases,
troubleshoot the HTTP connection problem and
 assist with drafting this README and the lab notes.

