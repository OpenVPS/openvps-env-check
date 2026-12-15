# openvps-env-check

أداة تقارن ملف `.env` بقالبه `.env.example` وتقول لك إيه اللي ناقص: مفاتيح مش موجودة، قيم فاضية، قيم لسه placeholder زي `changeme`، مفاتيح متكررة، وسطور مش صحيحة. مابتطبعش القيم نفسها أبداً، فتقدر تحط مخرجاتها في لوج الـ CI من غير ما تسرّب أي سر. بايثون 3 بدون مكتبات.

Compares a `.env` file with its `.env.example` template and reports the drift: keys that are missing, empty values, values still set to a placeholder like `changeme`, duplicated keys, and lines that are not assignments. It never prints values, so the output is safe to paste into a CI log. Pure Python 3, no dependencies.

## التثبيت / Install

```bash
git clone https://github.com/OpenVPS/openvps-env-check.git
cd openvps-env-check
```

## الاستخدام / Usage

```bash
# الافتراضي: .env مقابل .env.example
python3 env_check.py

# ملفات تانية
python3 env_check.py --env .env.production --template .env.example

# اقبل مفتاح فاضي، وتجاهل مفتاح مش محتاجه
python3 env_check.py --allow-empty APP_KEY --ignore SENTRY_DSN

# في CI: أي warning يفشل الـ build
python3 env_check.py --strict

# مخرجات JSON
python3 env_check.py --json
```

## إيه اللي بيتفحص / What it checks

| الحالة / Finding | النوع / Severity | المعنى / Meaning |
| --- | --- | --- |
| `missing` | error | المفتاح موجود في القالب ومش موجود في `.env` |
| `empty` | error | المفتاح موجود بس قيمته فاضية (`KEY=` أو `KEY=""`) |
| `placeholder` | error | القيمة لسه زي `changeme` أو `your_...` أو بين أقواس زي `<token>` |
| `duplicate` | error | نفس المفتاح معرّف أكتر من مرة |
| `syntax` | error | سطر مش `KEY=value` ولا تعليق |
| `extra` | warning | مفتاح في `.env` مش في القالب |

## الخيارات / Options

- `--env PATH`: الملف اللي بيتفحص (الافتراضي `.env`) / file to check.
- `--template PATH`: القالب المرجعي (الافتراضي `.env.example`) / reference template.
- `--allow-empty KEY`: مفتاح مسموح إنه يكون فاضي، يتكرر / key allowed to be empty, repeatable.
- `--ignore KEY`: مفتاح يتجاهله تماماً، يتكرر / key to skip, repeatable.
- `--allow-extra`: ميعملش warning على المفاتيح الزيادة / skip the extra-key warning.
- `--strict`: الـ warning يفشل كمان / warnings fail the run.
- `--json`: مخرجات JSON / JSON output.

## أكواد الخروج / Exit codes

- `0`: تمام، مفيش مشاكل / clean.
- `1`: فيه error، أو warning مع `--strict` / errors, or warnings under `--strict`.
- `2`: ملف مش موجود أو مش مقروء / a file could not be read.

## مثال في CI / CI example

```yaml
- name: Check env
  run: |
    cp .env.example .env
    python3 env_check.py --env .env --template .env.example --strict
```

بيشتغل مع أي ملف بيستخدم صيغة dotenv: `KEY=value`، `export KEY=value`، قيم بين علامات تنصيص، وتعليقات في آخر السطر.

Works with any dotenv-style file: `KEY=value`, `export KEY=value`, quoted values, and trailing `#` comments.

## الترخيص / License

MIT

<!-- push-webhook test 2026-12-15 19:15 EET: trivial commit, no script change -->
