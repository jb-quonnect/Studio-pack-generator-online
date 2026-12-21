# Studio Pack Generator Online

Application web qui fabrique des packs d'histoires audio pour les boîtes Lunii et les installe sur l'appareil depuis le navigateur.

Le projet est né comme une réécriture en Python et Streamlit de [jersou/studio-pack-generator](https://github.com/jersou/studio-pack-generator), un outil en ligne de commande écrit en Deno. Il a été développé avec l'aide d'assistants de code (Antigravity, puis Claude Code).

Projet indépendant, non affilié à Lunii SAS.

## Fonctions

- Recherche de podcasts dans iTunes et Radio France, ou import d'un flux RSS par son adresse.
- Import de fichiers audio et d'images, ou d'un dossier zippé.
- Rangement des épisodes en chapitres dans un explorateur : glisser-déposer, sélection multiple à la souris et au clavier, découpage par saison.
- Voix de navigation générées automatiquement avec Piper, ou gTTS en secours.
- Simulateur de navigation et modification du pack généré.
- Conversion au format natif Lunii, puis installation, tri et suppression des packs sur l'appareil branché en USB, avec Chrome ou Edge.

Appareils pris en charge : Lunii V2, vérifiée sur appareil. Les V1 passent par le même chemin sans avoir été testées. La prise en charge de la Lunii V3 est en cours de développement. Le ZIP au format Studio produit par l'appli n'est pas encore lisible par STUdio ni par les autres lecteurs compatibles.

## Lancer l'appli en local

Prérequis : Python 3.11 ou plus récent, et FFmpeg dans le PATH.

```bash
pip install -r requirements.txt
streamlit run app.py
```

L'appli répond sur http://localhost:8501.

## Déploiement

Le dépôt se déploie sur Coolify avec le build pack Dockerfile, port 8501. L'image installe FFmpeg, espeak-ng et Piper. Deux variables d'environnement facultatives activent les statistiques Umami : `UMAMI_URL` et `UMAMI_WEBSITE_ID`.

## Documentation

- [docs/PROJET.md](docs/PROJET.md) : état du projet et prochaines étapes.
- [docs/LUNII-FORMAT.md](docs/LUNII-FORMAT.md) : format natif des packs Lunii, V2 et V3.
- [docs/AUDIT-JURIDIQUE.md](docs/AUDIT-JURIDIQUE.md) : points juridiques.

## Crédits

| Projet | Apport |
|--------|--------|
| [jersou/studio-pack-generator](https://github.com/jersou/studio-pack-generator) | Projet d'origine : logique de génération des packs Studio |
| [marian-m12l/studio](https://github.com/marian-m12l/studio) | Format des packs Studio, implémentation de référence |
| [olup/lunii-admin-web](https://github.com/olup/lunii-admin-web) | Format natif Lunii et transfert depuis le navigateur |
| [o-daneel/Lunii.QT](https://github.com/o-daneel/Lunii.QT) | Méthode de chiffrement des Lunii V3 |
| [Aerion/rss-radio-france-pour-tous](https://github.com/Aerion/rss-radio-france-pour-tous) | Flux RSS Radio France |
| [rhasspy/piper](https://github.com/rhasspy/piper) | Synthèse vocale |

## Licence

Le code du projet est publié par jbq sous la licence [PolyForm Noncommercial 1.0.0](LICENSE) : vous pouvez l'utiliser, le modifier et le partager à des fins non commerciales, en citant la source. Le code repris de jersou/studio-pack-generator reste sous licence MIT. Les licences des dépendances sont détaillées dans [LICENSES.md](LICENSES.md).

## Avertissement

L'outil est destiné à un usage personnel et privé. Chaque utilisateur répond du respect des droits d'auteur des contenus qu'il traite.
