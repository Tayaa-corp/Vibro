{# Le nom du schéma est celui de la couche, sans préfixe. #}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {{ custom_schema_name or target.schema }}
{%- endmacro %}

{% macro techniques() -%}
    _magasin, _format, _livraison_id, _fichier, _recu_le, _date_metier, _ligne
{%- endmacro %}

{# Nombre écrit avec une virgule ou un point. Null si illisible. #}
{% macro decimal(colonne, echelle=2) -%}
    toDecimal64OrNull(replaceOne(trimBoth({{ colonne }}), ',', '.'), {{ echelle }})
{%- endmacro %}

{% macro horodatage(expression, format) -%}
    parseDateTimeOrNull({{ expression }}, '{{ format }}', 'Europe/Paris')
{%- endmacro %}

{# Texte UTF-8 à partir de l'encodage déclaré pour le format. Un octet invalide devient U+FFFD. #}
{% macro texte(colonne, encodage='UTF-8') -%}
    trimBoth({% if encodage == 'UTF-8' %}toValidUTF8({{ colonne }}){% else %}convertCharset({{ colonne }}, '{{ encodage }}', 'UTF-8'){% endif %})
{%- endmacro %}

{% macro oui_non(colonne, oui, non) -%}
    multiIf({{ colonne }} = '{{ oui }}', true, {{ colonne }} = '{{ non }}', false, null)
{%- endmacro %}

{# Clé de contrôle d'un code à barres (EAN-8 ou EAN-13). #}
{% macro cle_ean_valide(code) -%}
    (match({{ code }}, '^([0-9]{8}|[0-9]{13})$')
     and arraySum((c, i) -> toUInt8OrZero(c) * if(i % 2 = 1, 1, 3),
                  reverse(splitByString('', {{ code }})), arrayEnumerate(splitByString('', {{ code }}))) % 10 = 0)
{%- endmacro %}
