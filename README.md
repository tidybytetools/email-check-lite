<p>

![email-check-lite checking a sample list](assets/demo.gif)
  <a href="https://github.com/tidybytetools">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/tidybytetools/base64-lite/main/assets/tidybytetools-lockup-dark.png">
      <img alt="Tidy Byte Tools" src="https://raw.githubusercontent.com/tidybytetools/base64-lite/main/assets/tidybytetools-lockup-light.png" height="44">
    </picture>
  </a>
</p>

# email-check-lite

[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](https://github.com/tidybytetools/email-check-lite/blob/main/LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)
[![Tests](https://github.com/tidybytetools/email-check-lite/actions/workflows/tests.yml/badge.svg)](https://github.com/tidybytetools/email-check-lite/actions/workflows/tests.yml)

Free tool that checks a list of email addresses before you send to them. It looks at the address shape, asks DNS whether the domain takes email (MX record), and flags throwaway inboxes, shared inboxes like info@, and typos like gmial.com.

Need it at scale in the cloud? The pay-per-use [Email Verifier - Bulk Syntax, MX, Disposable & Role Check](https://apify.com/tidybytetools/email-verifier?utm_source=github&utm_medium=readme&utm_campaign=email-check-lite) on Apify costs $0.002 per unique email checked, repeats and blanks free. It uses a list of over 10,000 throwaway domains, flags free providers like Gmail, runs big lists in the cloud, and works from the Apify API, n8n, Make and MCP.

Plain code, not AI, so the same input always gives the same output. Runs on your own computer. Your files are never changed. MIT license. Python 3.10 and newer, on Windows, Mac and Linux.

Also searched as: ES: verificar correos electrónicos / PT: verificar e-mails / DE: E-Mail-Adressen prüfen / FR: vérifier des adresses e-mail / JA: メールアドレス検証

## Install

```
pip install git+https://github.com/tidybytetools/email-check-lite
```

Or use pipx, which keeps it in its own space: `pipx install git+https://github.com/tidybytetools/email-check-lite`

## Example

A real run on the sample file in this repo:

```
$ email-check-lite --file samples/list.txt --doh
VALID    ana@gmail.com                    shape is fine and the domain takes email
RISKY    info@github.com                  shared inbox, not a person
RISKY    bob@gmial.com                    the domain looks like a typo  (did you mean bob@gmail.com?)
RISKY    x@mailinator.com                 throwaway inbox
INVALID  nobody@no-such-domain-zz9.com    the domain does not exist
1 valid, 3 risky, 1 invalid, 0 unknown
```

## Use it

```
email-check-lite ana@example.com bob@gmial.com
email-check-lite --file list.txt --json
email-check-lite --file list.txt --no-dns     # shape checks only, fully offline
email-check-lite --file list.txt --doh        # use DNS over HTTPS (Cloudflare, then Google)
```

Run `email-check-lite --help` to see every option.

## Good to know

- It only reads. It prints the results (add `--json` for scripts) and never changes or writes files.
- Exit codes: `0` all good, `1` some items failed or need a look, `2` bad input or options. Handy in scripts and CI.
- Add `-v` to see what it is doing.

## Honest limits (this is the free version)

- It never sends an email or talks to a mail server, so it cannot prove a mailbox exists. It says what it checked.
- A short starter list of throwaway domains (20). The cloud version has over 10,000.
- Text file or command line input, one address at a time (no CSV columns, no parallel checks).

Need more? The [Email Verifier - Bulk Syntax, MX, Disposable & Role Check](https://apify.com/tidybytetools/email-verifier?utm_source=github&utm_medium=readme&utm_campaign=email-check-lite) actor on Apify uses a list of over 10,000 throwaway domains, flags free providers like Gmail, runs big lists in the cloud, and works from the Apify API, n8n, Make and MCP.

## Tests

```
python -m unittest discover -s tests -v
```

## Links

- [Apify cloud version](https://apify.com/tidybytetools/email-verifier?utm_source=github&utm_medium=readme&utm_campaign=email-check-lite)
- [Tidy Byte Tools](https://tidybytetools.com/?utm_source=github&utm_medium=readme&utm_campaign=email-check-lite): more free and paid developer tools

Made by Tidy Byte Tools. If this helped, a star helps others find it.
