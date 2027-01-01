<div align="center">

<img src="https://raw.githubusercontent.com/inakifeliu/Daikin_Altherma/main/custom_components/daikin_altherma_lan/brand/icon.png" alt="" width="96">

# Daikin Altherma LAN

**Local control of Daikin Altherma heat pumps in Home Assistant**

[![Release](https://img.shields.io/github/v/release/inakifeliu/Daikin_Altherma)](https://github.com/inakifeliu/Daikin_Altherma/releases)
[![Validate](https://github.com/inakifeliu/Daikin_Altherma/actions/workflows/validate.yaml/badge.svg?branch=main)](https://github.com/inakifeliu/Daikin_Altherma/actions/workflows/validate.yaml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](https://github.com/inakifeliu/Daikin_Altherma/blob/main/LICENSE)

**[English](#english)** · **[Català](#català)**

<img src="https://raw.githubusercontent.com/inakifeliu/Daikin_Altherma/main/docs/images/dashboard-en.png" alt="Home Assistant dashboard with the heating, hot water and status controls">

</div>

## English

Home Assistant integration for Daikin Altherma heat pumps with a **BRP069A61** or **BRP069A62** LAN adapter. It reads and controls the heat pump over your home network, without the cloud.

| | |
|---|---|
| 🏠 **Local** | Talks directly to the adapter |
| 🔥 **Heating and cooling** | On/off and mode as separate controls, plus water temperature offsets |
| 🚿 **Hot water** | On/off, tank temperature, Powerful mode and schedule |
| 📱 **Error alerts** | A message on your phone with the error code |
| 🌍 **Five languages** | English, Catalan, Spanish, French and German |

This is an independent project, not affiliated with Daikin. Tested with an EHVX16S26CB9W and a BRP069A61 running software 436CC180000. The screenshots come from a demo installation with simulated data.

<!-- ha-marketplace:exclude-start -->
### Installation

Requires Home Assistant 2026.11 or later.

[![Open the repository in the Home Assistant Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=inakifeliu&repository=Daikin_Altherma&category=integration)

Or by hand:

1. Go to *Settings → Marketplace → Add from link*.
2. Paste `https://github.com/inakifeliu/Daikin_Altherma` and install it. You need a connected GitHub account.
3. Restart Home Assistant.
<!-- ha-marketplace:exclude-end -->

### Setup

1. Go to *Settings → Devices & services → Add integration* and choose **Daikin Altherma LAN**.
2. Enter the IP address of the adapter. Reserve a fixed IP for it in your router.

If the address changes later, use *Reconfigure* in the integration menu. Your entities are kept.

### Devices

At startup the integration finds everything the adapter offers, and only creates the entities your heat pump has.

| Heating and cooling | Hot water |
|---|---|
| <img src="https://raw.githubusercontent.com/inakifeliu/Daikin_Altherma/main/docs/images/heating-en.png" alt="Heating device page"> | <img src="https://raw.githubusercontent.com/inakifeliu/Daikin_Altherma/main/docs/images/hot-water-en.png" alt="Hot water device page"> |

| Device | Entities |
|---|---|
| **Heating and cooling** | Power switch, mode selector (heating, cooling, auto), combined climate control, indoor, outdoor and flow temperatures, targets and offsets, error code and status |
| **Hot water** | Power switch, water heater, tank temperature, Powerful mode, active schedule, next change, error code and status |
| **Adapter** | Test notification button, IP address, communication errors and error code |

- **Energy** sensors are only created if the adapter has consumption data. Some heat pumps do not provide it.
- **Disabled by default:** holiday mode and its dates, child lock and adapter restart, because not every adapter is confirmed to accept them, and the adapter clock, because it changes on every reading.
- **Flow temperature control:** if the heat pump works this way (*LWT control*), the adapter offers no room target. The climate control then shows no target temperature, and you adjust the curve with the offsets, from −10 to +10 °C.

### Error alerts on your phone

<img src="https://raw.githubusercontent.com/inakifeliu/Daikin_Altherma/main/docs/images/options-en.png" alt="Integration options with the devices that get the notifications" width="520">

Open the integration options and choose one or more devices with a `notify` entity, such as phones with the Home Assistant app. If the heat pump reports an error or an emergency, you get a message like this:

> **Heat pump error**<br>
> Heating: error code 7H-01

- You get one message per error, and another if the code changes, even if Home Assistant restarts.
- You get another message when the error is resolved. You can turn this off.
- Optional: minor warnings, and losing the connection to the adapter for 10 minutes.

Press **Test notification** on the adapter device to check that messages arrive.

### Help

Open an [issue](https://github.com/inakifeliu/Daikin_Altherma/issues) and attach the integration diagnostics. Network data and serial numbers are hidden in them, and the PIN is never read.

---

## Català

<img src="https://raw.githubusercontent.com/inakifeliu/Daikin_Altherma/main/docs/images/dashboard-ca.png" alt="Panell de Home Assistant amb els controls de calefacció, aigua calenta i estat">

Integració de Home Assistant per a bombes de calor Daikin Altherma amb adaptador LAN **BRP069A61** o **BRP069A62**. Llegeix i controla la màquina per la xarxa de casa, sense passar pel núvol.

| | |
|---|---|
| 🏠 **Local** | Parla directament amb l'adaptador |
| 🔥 **Calefacció i refrigeració** | Engegada i mode en controls separats, i ajustos de la temperatura de l'aigua |
| 🚿 **Aigua calenta** | Engegada, temperatura del dipòsit, mode Powerful i programa |
| 📱 **Avisos d'error** | Un missatge al mòbil amb el codi d'error |
| 🌍 **Cinc idiomes** | Català, castellà, anglès, francès i alemany |

És un projecte independent, sense cap relació amb Daikin. Provat amb una EHVX16S26CB9W i un BRP069A61 amb software 436CC180000. Les captures són d'una instal·lació de demostració amb dades simulades.

<!-- ha-marketplace:exclude-start -->
### Instal·lació

Cal Home Assistant 2026.11 o posterior.

[![Obre el repositori al Marketplace de Home Assistant.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=inakifeliu&repository=Daikin_Altherma&category=integration)

O bé manualment:

1. Ves a *Configuració → Marketplace → Afegeix des d'un enllaç*.
2. Enganxa-hi `https://github.com/inakifeliu/Daikin_Altherma` i instal·la-la. Cal tenir un compte de GitHub connectat.
3. Reinicia Home Assistant.
<!-- ha-marketplace:exclude-end -->

### Configuració

1. Ves a *Configuració → Dispositius i serveis → Afegeix integració* i tria **Daikin Altherma LAN**.
2. Escriu la IP de l'adaptador. Reserva-li una IP fixa al router.

Si més endavant canvia d'adreça, fes servir *Reconfigura* al menú de la integració. Les entitats es mantenen.

### Dispositius

En arrencar, la integració busca tot el que ofereix l'adaptador i només crea les entitats que té la teva màquina.

| Calefacció i refrigeració | Aigua calenta |
|---|---|
| <img src="https://raw.githubusercontent.com/inakifeliu/Daikin_Altherma/main/docs/images/heating-ca.png" alt="Pàgina del dispositiu de climatització"> | <img src="https://raw.githubusercontent.com/inakifeliu/Daikin_Altherma/main/docs/images/hot-water-ca.png" alt="Pàgina del dispositiu d'aigua calenta"> |

| Dispositiu | Entitats |
|---|---|
| **Calefacció i refrigeració** | Interruptor d'engegada, selector de mode (calefacció, refrigeració, automàtic), control de clima que ho combina tot, temperatures interior, exterior i d'impulsió, consignes i ajustos, codi d'error i estat |
| **Aigua calenta** | Interruptor d'engegada, escalfador d'aigua, temperatura del dipòsit, mode Powerful, programa actiu, proper canvi, codi d'error i estat |
| **Adaptador** | Botó d'avís de prova, adreça IP, errors de comunicació i codi d'error |

- **Energia:** els sensors només es creen si l'adaptador té dades de consum. Algunes màquines no en donen.
- **Desactivades per defecte:** el mode vacances i les seves dates, el bloqueig infantil i el reinici de l'adaptador, perquè no s'ha confirmat que tots els adaptadors els acceptin, i el rellotge de l'adaptador, perquè canvia a cada lectura.
- **Control per temperatura d'impulsió:** si la màquina treballa així (*LWT control*), l'adaptador no ofereix cap consigna d'ambient. El control de clima no mostra temperatura objectiu i la corba s'ajusta amb els números d'ajust, de −10 a +10 °C.

### Avisos d'error al mòbil

<img src="https://raw.githubusercontent.com/inakifeliu/Daikin_Altherma/main/docs/images/options-ca.png" alt="Opcions de la integració amb els dispositius que reben els avisos" width="520">

Obre les opcions de la integració i tria un o més dispositius que tinguin una entitat `notify`, com els mòbils amb l'aplicació de Home Assistant. Si la màquina dona un error o entra en emergència, rebràs un missatge com aquest:

> **Error a l'aerotèrmia**<br>
> Clima: codi d'error 7H-01

- Reps un missatge per error, i un altre si canvia el codi, encara que es reiniciï Home Assistant.
- Quan l'error es resol, reps un altre missatge. Es pot desactivar.
- Opcional: els avisos lleus de la màquina i la pèrdua de connexió amb l'adaptador durant 10 minuts.

Prem **Avís de prova** al dispositiu de l'adaptador per comprovar que els missatges arriben.

### Ajuda

Obre una [incidència](https://github.com/inakifeliu/Daikin_Altherma/issues) i adjunta-hi els diagnòstics de la integració. Les dades de xarxa i els números de sèrie hi surten ocults, i el PIN no es llegeix mai.

---

[MIT](https://github.com/inakifeliu/Daikin_Altherma/blob/main/LICENSE)
