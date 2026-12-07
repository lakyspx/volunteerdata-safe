# Evaluation results

Forms: 41. Personal data items in the answer key: 392.

## 1. Detection

| Type | Where | Correct | False alarms | Missed | Precision | Recall |
|---|---|---:|---:|---:|---:|---:|
| address | own column | 41 | 0 | 0 | 100% | 100% |
| address | inside text | 5 | 0 | 0 | 100% | 100% |
| birth_date | own column | 41 | 0 | 0 | 100% | 100% |
| birth_date | inside text | 3 | 0 | 0 | 100% | 100% |
| email | own column | 41 | 0 | 0 | 100% | 100% |
| email | inside text | 3 | 0 | 5 | 100% | 38% |
| health | own column | 21 | 0 | 0 | 100% | 100% |
| iin | own column | 41 | 0 | 0 | 100% | 100% |
| name | own column | 41 | 0 | 0 | 100% | 100% |
| name | inside text | 45 | 0 | 0 | 100% | 100% |
| phone | own column | 41 | 0 | 0 | 100% | 100% |
| phone | inside text | 49 | 0 | 7 | 100% | 88% |
| social | inside text | 8 | 0 | 0 | 100% | 100% |
| **all** | own column | 267 | 0 | 0 | 100% | 100% |
| **all** | inside text | 113 | 0 | 12 | 100% | 90% |

## 2. Personal data still readable in the shared file

| File | Items still readable | Smallest group (k) |
|---|---:|---:|
| Original CSV | 392 of 392 | - |
| Shift scheduling | 0 of 392 | 1 |
| Uniform pickup | 0 of 392 | 2 |
| Interview shortlist | 21 of 392 | 4 |

## 3. Missed items

- form 2, motivation, phone: `8.707.786.57.97`
- form 9, motivation, email: `temirlan.iska0 собака mail.ru`
- form 11, motivation, phone: `8.701.831.24.02`
- form 14, motivation, phone: `8.776.414.33.37`
- form 16, motivation, email: `aigerim.omar96 собака inbox.ru`
- form 18, motivation, phone: `8.775.836.45.07`
- form 20, motivation, email: `erasylkim4 собака inbox.ru`
- form 21, motivation, phone: `8.775.557.21.01`
- form 25, motivation, email: `asel_ahme собака inbox.ru`
- form 35, motivation, phone: `8.771.341.21.36`
- form 39, motivation, phone: `8.707.682.99.18`
- form 40, motivation, email: `madina.tule2 собака mail.kz`

Found only in part (counted as missed):

- none

## 4. False alarms

- none

## 5. What leaked into shared files

**Shift scheduling**
- nothing

**Uniform pickup**
- nothing

**Interview shortlist**
- form 2, phone: `+7 707 786 57 97`
- form 2, phone: `8.707.786.57.97`
- form 9, email: `temirlan.iska0 собака mail.ru`
- form 11, phone: `+7 701 831 24 02`
- form 11, phone: `8.701.831.24.02`
- form 14, phone: `+7 776 414 33 37`
- form 14, phone: `87764143337`
- form 14, phone: `8.776.414.33.37`
- form 16, email: `aigerim.omar96 собака inbox.ru`
- form 18, phone: `+7 775 836 45 07`
- form 18, phone: `8.775.836.45.07`
- form 20, email: `erasylkim4 собака inbox.ru`
- form 21, phone: `+77755572101`
- form 21, phone: `8.775.557.21.01`
- form 25, email: `asel_ahme собака inbox.ru`
- form 35, phone: `+77713412136`
- form 35, phone: `8.771.341.21.36`
- form 35, phone: `8-771-341-21-36`
- form 39, phone: `+77076829918`
- form 39, phone: `8.707.682.99.18`
- form 40, email: `madina.tule2 собака mail.kz`
