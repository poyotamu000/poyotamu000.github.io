---
layout: page
permalink: /publications/
title: Works & Publications
# description: selected works and publications, plus awards, grants, and media.
nav: true
nav_order: 2
_styles: |
  ol.bibliography {
    list-style: decimal;
    padding-left: 1.5rem;
    margin-top: 0.25rem;
  }

  ol.bibliography li {
    margin-bottom: 0.5rem;
    font-size: 0.93rem;
    line-height: 1.35;
  }

  ol.bibliography li .pub-title {
    font-weight: 400;
  }

  ol.bibliography li .self-author {
    font-weight: 700;
  }

  h2 {
    margin-top: 1.6rem;
    margin-bottom: 0.45rem;
    font-size: 1.45rem;
    font-weight: 700;
  }

  h2.bibliography {
    display: none;
  }
---

<!-- _pages/publications.md -->

<!-- Add `pubtype` to each BibTeX entry using one of: `international_journal`, `international_conference`, `domestic_journal`, `domestic_conference`. -->

## International Journal Papers

{% bibliography --template bib-compact --group_by none --query @*[pubtype=international_journal] %}

## International Conference Proceedings (Peer Reviewed)

{% bibliography --template bib-compact --group_by none --query @*[pubtype=international_conference] %}

## Domestic Journal Papers

{% bibliography --template bib-compact --group_by none --query @*[pubtype=domestic_journal] %}

## Domestic Conference Proceedings

{% bibliography --template bib-compact --group_by none --query @*[pubtype=domestic_conference] %}

## Invited Talks

{% assign empty_array = '' | split: ',' %}
{% assign entries = site.data.talks.entries | default: empty_array %}
{% if entries.size > 0 %}
{% include publications/talk-list.liquid %}
{% else %}
No invited talks listed yet.
{% endif %}

## Awards

{% assign entries = site.data.awards.entries | default: empty_array %}
{% if entries.size > 0 %}
{% include publications/entry-list.liquid %}
{% else %}
No awards listed yet.
{% endif %}

## Grants-in-Aid and Scholarship

{% assign entries = site.data.grants.entries | default: empty_array %}
{% if entries.size > 0 %}
{% include publications/grants-simple-list.liquid %}
{% else %}
No grants or scholarships listed yet.
{% endif %}

## Media

{% assign entries = site.data.media.entries | default: empty_array %}
{% if entries.size > 0 %}
{% include publications/entry-list.liquid %}
{% else %}
No media items listed yet.
{% endif %}
