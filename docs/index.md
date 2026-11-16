# Fabrika -- documentation

Tek pipeline, çok kanal, PC'siz otomatik kısa video üretimi ve yayını (GitHub Actions + Telegram).

This directory is a wiki maintained by an LLM: linked markdown pages, nothing outside the
repository. The rules are in [`CLAUDE.md`](CLAUDE.md).

## Start here

1. [[calisma-akisi]] -- bir çalışmada ne olur, video nasıl üretilip yüklenir

Wiki çalıştıkça büyür: yeni bir bölümde çalışıldığında o bölümün sayfası eklenir.

---

## concepts

(henüz sayfa yok)

## architecture

- [[calisma-akisi]] -- review → publish → generate → publish sırası, onaylı/otomatik yayın

## subsystems

(henüz sayfa yok)

## decisions

(henüz sayfa yok)

## reference

(henüz sayfa yok)

## operations

(henüz sayfa yok)

## history

(henüz sayfa yok)

---

## Using this wiki

```
/docs-sync     right after a deploy or release -- reads only what changed since verified_at
/docs-lint     integrity check (orphans, broken links, broken sources, stale, unverified)
/docs-query    ask the docs. If it is not there, the answer says so
/docs-status   commits not yet reflected, stale pages, recent work
```

Every page carries `verified_at`, the commit it was checked against. Change code, run
`/docs-sync`.
