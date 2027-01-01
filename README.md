# Daikin Altherma LAN

Integració local de Home Assistant per a bombes de calor Daikin Altherma amb adaptador LAN **BRP069A61** o **BRP069A62**. Llegeix i controla la màquina directament per la xarxa de casa, sense passar pel núvol.

> **In English:** local Home Assistant integration for Daikin Altherma heat pumps with a BRP069A61/A62 LAN adapter. It discovers everything the adapter exposes and talks to it directly over your network, without the cloud. It can also notify your phone when the heat pump reports an error. The interface is available in English, Catalan, Spanish, French and German.

Projecte independent, sense cap relació amb Daikin. Provat amb una EHVX16S26CB9W i un BRP069A61 amb software 436CC180000.

<!-- ha-marketplace:exclude-start -->
## Instal·lació

Cal Home Assistant 2026.11 o posterior.

[![Obre el repositori al Marketplace de Home Assistant.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=inakifeliu&repository=Daikin_Altherma&category=integration)

O bé manualment:

1. Ves a *Configuració → Marketplace → Afegeix des d'un enllaç* (*Add from link*).
2. Enganxa-hi `https://github.com/inakifeliu/Daikin_Altherma` i instal·la-la. Cal tenir un compte de GitHub connectat.
<!-- ha-marketplace:exclude-end -->

## Configuració

Ves a *Configuració → Dispositius i serveis → Afegeix integració → Daikin Altherma LAN* i escriu la IP de l'adaptador. Convé reservar-li una IP fixa al router.

L'interval de lectura és de 30 segons i es pot canviar a les opcions de la integració (entre 10 i 600).

Si l'adaptador canvia d'adreça, fes servir *Reconfigura* al menú de la integració. Les entitats es mantenen.

## Avisos d'error al mòbil

A les opcions de la integració, tria un o més dispositius que tinguin una entitat `notify`, com els mòbils amb l'aplicació de Home Assistant. Quan la màquina doni un error o entri en emergència, rebràs un missatge amb el codi que indiqui l'adaptador.

- S'envia un sol missatge per error, i un altre si canvia el codi. Es recorda encara que reiniciïs Home Assistant.
- Quan l'error es resol, arriba un altre missatge. Es pot desactivar.
- Opcionalment, també pot avisar dels avisos lleus de la màquina i de la pèrdua de connexió amb l'adaptador durant 10 minuts.

El botó *Avís de prova* del dispositiu de l'adaptador serveix per comprovar que els missatges arriben.

## Dispositius i entitats

En arrencar, la integració recorre tot el que ofereix l'adaptador i només crea les entitats que existeixen a la teva màquina.

| Dispositiu | Entitats |
|---|---|
| Climatització | Selector de mode (calefacció, refrigeració, auto), interruptor per engegar i parar, control de clima que ho combina tot, temperatures interior, exterior i d'impulsió, consignes i ajustos d'impulsió, mode de control, codi d'error, versions de software i estats (error, actiu, avís, emergència, vacances) |
| Aigua calenta | Interruptor per engegar i parar, escalfador d'aigua, temperatura del dipòsit, mode Powerful, programa actiu, proper canvi programat i estats |
| Adaptador | Botó d'avís de prova, adreça IP, errors de comunicació P1P2, desconnexions i codi d'error |

Els sensors d'energia només es creen si l'adaptador té dades de consum. Algunes màquines no en donen.

Aquestes entitats estan desactivades per defecte perquè no s'ha confirmat que tots els adaptadors acceptin l'ordre: mode vacances i les seves dates, bloqueig infantil i reinici de l'adaptador. El rellotge de l'adaptador també ho està, perquè canvia a cada lectura.

## Control per temperatura d'impulsió

Si la màquina treballa per temperatura d'impulsió (*LWT control*), l'adaptador no ofereix cap consigna d'ambient. En aquest cas el control de clima no mostra temperatura objectiu i la corba s'ajusta amb els números d'ajust (de −10 a +10 °C).

## Problemes

Obre una [incidència](https://github.com/inakifeliu/Daikin_Altherma/issues) i adjunta-hi els diagnòstics de la integració. Les dades de xarxa i els números de sèrie hi surten ocults, i el PIN no es llegeix mai.

## Llicència

[MIT](LICENSE)
