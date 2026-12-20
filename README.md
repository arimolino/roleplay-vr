# RolePlay VR

Prototipo di visore a 360° per cardboard, pensato per campagne di gioco di ruolo da seduti.

Apri la pagina dal telefono, scegli il personaggio e premi "Entra con il cardboard". Fissa un punto luminoso per 1,5 secondi per esaminarlo.

## Console del master

`master.html` è la console del master, da aprire su PC o tablet: giocatori (PF, PF temporanei, CA, slot, tiri contro la morte), dove guarda ciascuno, hotspot e indizi (anche privati), pergamena a tutti o a uno, prove con CD, proposte di tiro da accettare o rifiutare, zaini e iniziativa.

Per ora console e visori si parlano solo tra schede dello stesso browser (per provarli insieme sullo stesso PC) o dentro claude.ai. Il collegamento vero tra dispositivi diversi passa da `net.js`, l'unico file da cambiare quando scegliamo il servizio di sincronizzazione.
