# Site Eightball Society — eightballsociety.fr

Les textes, prix et photos se modifient depuis **eightballsociety.fr/admin**.
Chaque publication met le site à jour automatiquement en 1 à 2 minutes.

## Contenu du dossier

- `content/` : tous les textes et prix (un fichier par page, plus les coordonnées)
- `static/` : le style du site, les polices, les icônes, l'espace /admin et les photos (`static/assets/photos`)
- `images-site/` : versions optimisées des photos d'origine (ne pas toucher)
- `build.py` : fabrique le site à partir de `content/` (lancé par Netlify)
- `netlify.toml`, `requirements.txt` : réglages pour Netlify

## Astuces d'écriture dans /admin

- Un retour à la ligne dans un titre = un retour à la ligne sur le site.
- Un lien : `[texte affiché](https://adresse.fr)`
- Pages légales : `## ` en début de ligne pour un intertitre, une ligne vide pour un nouveau paragraphe.
- Les photos envoyées sont redimensionnées automatiquement (formats JPG, PNG, WebP et HEIC d'iPhone).
