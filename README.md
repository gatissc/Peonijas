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

## Veikali, kas bloķē GitHub (Dutch-Bulbs, Eurohosta)

Šie veikali atsakās apkalpot automātiskus apmeklējumus, tāpēc lapu saglabā pats:

1. Atver pārlūkā <https://dutch-bulbs.com/peonies/> vai <https://www.eurohosta.com/perennials/peonies>.
2. Ctrl+S, veids **Webpage, HTML Only**. Ja preces ir vairākās lapās, saglabā katru ar citu nosaukumu. Dutch-Bulbs kārto pārdodamās preces pirmajās 4 lapās.
3. GitHub mapē `manuali/dutchbulbs` vai `manuali/eurohosta` izvēlies **Add file → Upload files** un ievelc failus.

Pārbaude sākas pati, un pēc ielasīšanas faili tiek izdzēsti. Par datumu pieņem augšupielādes dienu.

Dutch-Bulbs to var darīt automātiski Windows dators: `dutchbulbs-automatika.zip` → `Uzstadit.cmd`.

## Poga "Atjaunot"

Rezultātu lapas poga palaiž to pašu pārbaudi. Pirmajā reizē tā prasa GitHub atslēgu (fine-grained token) tikai šim repozitorijam ar atļauju **Actions: Read and write**. Atslēga glabājas pārlūkā. Veikalus ar `manuali: true` poga neatjauno.

## Uzturēšana

- **Jauns veikals:** nokopē ierakstu `veikali.yaml` un pārbaudi ar `python -m peonijas --izmegini kods`.
- **Viena šķirne ar dažādu rakstību:** pieraksti `sinonimi.yaml`. Labojums attiecas arī uz jau savākto vēsturi.
- **Biežums:** `cron` rinda failā `.github/workflows/cenas.yml`.
- **Kļūdas:** ja nevar nolasīt pārlūkā saglabātu lapu, veikalu ar `obligats: true` vai nevienu veikalu, darbs beidzas ar kļūdu un GitHub atsūta e-pastu. Citu veikalu kļūdas redzamas pārskata lapas apakšā.
- **Daugmales peonijas:** cenrādis katru gadu ir jaunā lapā, tāpēc pavasarī jānomaina adrese.

## Kā tiek salīdzināts

Cenas ir par vienu stādu un bez piegādes. Vairāku stādu iepakojumi glabājas datubāzē, bet zemākās cenas noteikšanā nepiedalās. Sakņu izmērs un podoti/kailsakņu stādi netiek atdalīti. Rīks ievēro `robots.txt` un starp lapām gaida 2 sekundes.

Testi: `pip install pytest && python -m pytest`
