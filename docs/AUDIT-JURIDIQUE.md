# Points juridiques à surveiller

Relevé fait le 21 décembre 2026 pour décider si le dépôt et le site peuvent rester publics. Ce texte n'est pas un avis d'avocat : il repère les sujets et propose des précautions. Avant toute diffusion plus large ou tout usage commercial, un juriste en propriété intellectuelle devrait le relire.

Contexte : c'est un projet personnel de JB, à titre de particulier, sans revenu. Le site sert à JB et à quelques membres de la communauté des bidouilleurs Lunii. Aucune société n'édite le site ni le code, et aucune ne doit être citée dans le dépôt ou sur le site.

## Chiffrement Lunii et interopérabilité

L'appli écrit sur la Lunii des packs créés par l'utilisateur, dans le format que l'appareil sait lire. Pour cela elle chiffre le début de chaque fichier avec la clé commune des V2 ou avec la clé tirée du numéro de série des V3. Elle ne déchiffre jamais les histoires achetées sur le Luniistore et n'en copie aucune.

Le droit français autorise l'étude d'un logiciel pour le rendre interopérable avec un logiciel créé indépendamment (article L.122-6-1 IV du Code de la propriété intellectuelle, issu de la directive européenne 2009/24). L'article L.331-5 du même code prévoit que les mesures techniques de protection ne doivent pas empêcher l'interopérabilité. Contourner une mesure technique qui protège une œuvre reste en revanche sanctionné (article L.335-3-1). La position de l'appli est la plus favorable de ces cas : elle protège le contenu de l'utilisateur et ne touche pas aux œuvres de Lunii ou des éditeurs.

La clé commune V2 et la méthode V3 sont publiées depuis plusieurs années par STUdio, lunii-admin-web et Lunii.QT. Le risque principal est contractuel : les conditions d'utilisation de Lunii peuvent exclure la garantie d'un appareil modifié. Précautions :

- ne jamais ajouter de fonction qui déchiffre, exporte ou copie un pack officiel ;
- écrire dans le README et sur le site que le projet est indépendant de Lunii ;
- ne pas publier de clé propre à un appareil, ni de fichier `.md` réel, dans le dépôt ou dans un ticket.

## Marque Lunii

Citer « Lunii » pour dire que l'appli fonctionne avec ses appareils est admis : le code de la propriété intellectuelle autorise l'usage d'une marque pour indiquer la destination d'un produit (article L.713-6), à condition de ne pas laisser croire à un lien avec la marque. Le nom de l'appli ne contient pas « Lunii », ce qui va dans le bon sens. Il faut éviter le logo et la charte graphique de Lunii, et ajouter la mention « non affilié ».

## Contenus des podcasts

Le serveur télécharge les épisodes, les réencode et les assemble en pack. L'exception de copie privée couvre la copie faite par l'utilisateur pour son usage. Les tribunaux ont jugé qu'un service qui réalise lui-même la copie pour ses utilisateurs ne bénéficie pas de cette exception (affaire Wizzgo, 2008). Le risque reste faible tant que le site ne conserve pas les fichiers, ne propose pas de catalogue et reste réservé à un petit nombre d'utilisateurs, mais il existe. Précautions :

- supprimer les fichiers dès que le pack est téléchargé, ce que le code ne fait pas encore (voir [AUDIT-2026-12.md](AUDIT-2026-12.md)) ;
- corriger la mention légale du site, qui affirme déjà cette suppression ;
- ne jamais proposer de packs tout faits au téléchargement.

## API Radio France

La recherche Radio France appelle une API interne de l'application mobile avec un jeton écrit dans le code public. Radio France n'a pas autorisé cet usage. Le risque est la révocation du jeton et un manquement à leurs conditions d'utilisation. Précautions : retirer le jeton du dépôt et le passer en variable d'environnement, puis regarder si l'API ouverte de Radio France, accessible avec une clé personnelle, suffit pour ce besoin.

## Luniistore

Le gestionnaire « Ma Lunii » interroge l'API du Luniistore avec un compte invité pour afficher le titre des packs officiels installés. C'est une lecture d'informations publiques, à faible risque. Si Lunii bloque cet accès, l'appli doit seulement afficher l'identifiant du pack.

## Licences

- Le dépôt n'a pas de fichier de licence. Par défaut, personne n'a le droit de réutiliser le code, alors que le README annonçait une licence MIT jusqu'au 21 décembre 2026. Il faut choisir et ajouter un fichier `LICENSE`.
- JB veut que le code soit partageable, sans usage commercial et avec citation de la source. Licence retenue le 21 décembre 2026, au nom du pseudo « jbq » (fichier [LICENSE](../LICENSE)) : la [PolyForm Noncommercial 1.0.0](https://polyformproject.org/licenses/noncommercial/1.0.0/), écrite pour du logiciel : elle autorise l'usage, la modification et la diffusion à des fins non commerciales, et oblige à transmettre la licence et la mention « Required Notice » qui cite l'auteur et le dépôt. Elle n'impose pas de publier les versions modifiées sous la même licence. L'autre candidate, la CC BY-NC-SA 4.0, ajoute cette obligation, mais Creative Commons déconseille ses licences pour du code. Aucune des deux n'est une licence « open source » au sens de l'OSI, et GitHub affichera « Other ». La licence ne s'applique qu'au code écrit pour ce projet : les parties reprises de jersou gardent leur licence MIT.
- Le projet d'origine, jersou/studio-pack-generator, est sous licence MIT : il faut conserver sa mention de copyright.
- Lunii.QT est sous GPL-3.0. Pour la V3, l'appli doit réimplémenter la méthode, qui est une suite d'opérations et n'est pas protégée en tant que telle, sans recopier son code.
- lunii-admin-web n'a pas de licence. Si [lunii_manager.js](../static/lunii_manager.js) en recopie des passages, ils ne sont pas réutilisables en droit strict. Il faudrait demander une licence à son auteur ou réécrire ces passages.
- Piper est sous licence MIT jusqu'à la version 1.2, sous GPL-3.0 à partir de la version 1.3. Le site l'utilise comme programme sur le serveur sans le distribuer, ce que la GPL-3.0 n'interdit pas. [LICENSES.md](../LICENSES.md) doit indiquer la bonne licence.
- STUdio, dont viennent le format des packs et des éléments de référence, est sous MPL-2.0.

## Obligations du site

- Mentions légales (loi pour la confiance dans l'économie numérique) : un particulier qui publie un site à titre non professionnel peut ne pas afficher son identité. Il doit alors afficher le nom, l'adresse et le téléphone de l'hébergeur, et avoir donné son identité à cet hébergeur. Le site n'affiche aujourd'hui qu'un avertissement d'usage, corrigé le 21 décembre 2026 : il ne prétend plus que les fichiers sont supprimés après la génération.
- Données personnelles : les journaux du serveur conservent les adresses IP, et les statistiques Umami, qui fonctionnent, enregistrent les visites sans cookie. Une courte page « Confidentialité » suffit : quelles données, combien de temps, qui contacter.
