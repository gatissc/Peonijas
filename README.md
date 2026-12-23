# Peoniju cenas

Reizi nedēļā (pirmdienas rītā) nolasa peoniju cenas veikalos no `veikali.yaml`, sapāro vienādas šķirnes un saglabā cenu vēsturi.

| Fails | Kas tajā ir |
|---|---|
| `data/peonijas.db` | SQLite datubāze; ērtākais skats ir `cenu_vesture` |
| `data/cenu_vesture.csv` | tas pats Excel vajadzībām |
| `data/iespejamas_sakritibas.csv` | līdzīgi nosaukumi, kas varbūt ir viena šķirne |
| `docs/index.html` | pārskata lapa ar cenu līknēm |

## Uzstādīšana

1. Izveido GitHub repozitoriju un augšupielādē visu šīs mapes saturu, arī slēpto mapi `.github`.
2. **Actions → Peoniju cenas → Run workflow**. Pēc dažām minūtēm `data` un `docs` būs aizpildīti. Darba kopsavilkumā redzams, cik preču nolasīts katrā veikalā.
3. **Settings → Pages → Deploy from a branch → `main`, `/docs`**. Pārskats būs adresē `https://<lietotājs>.github.io/<repozitorijs>/`. Bezmaksas kontā Pages darbojas tikai publiskam repozitorijam; privātā lejupielādē `docs/index.html` un atver pārlūkā.

## Uzturēšana

- **Jauns veikals:** nokopē ierakstu `veikali.yaml` un pārbaudi ar `python -m peonijas --izmegini kods`.
- **Viena šķirne ar dažādu rakstību:** pieraksti `sinonimi.yaml`. Labojums attiecas arī uz jau savākto vēsturi.
- **Biežums:** `cron` rinda failā `.github/workflows/cenas.yml`.
- **Kļūdas:** ja nevar nolasīt veikalu ar `obligats: true` (Dutch-Bulbs) vai nevienu veikalu, darbs beidzas ar kļūdu un GitHub atsūta e-pastu. Citu veikalu kļūdas redzamas pārskata lapas apakšā.
- **Daugmales peonijas:** cenrādis katru gadu ir jaunā lapā, tāpēc pavasarī jānomaina adrese.

## Kā tiek salīdzināts

Cenas ir par vienu stādu un bez piegādes. Vairāku stādu iepakojumi glabājas datubāzē, bet zemākās cenas noteikšanā nepiedalās. Sakņu izmērs un podoti/kailsakņu stādi netiek atdalīti. Rīks ievēro `robots.txt` un starp lapām gaida 2 sekundes.

Testi: `pip install pytest && python -m pytest`
