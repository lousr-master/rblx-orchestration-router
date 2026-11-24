TEMPLATE RULES (every task follows these)

1\. You build a template, not a finished game. A person will change it later. Make every part easy to change.

2\. Values first. Put every gameplay number, color, text, name and timing in the Config folder. Each system has one Config file. Shared names (instances, tags, attributes, folders) go in the shared Config file. Next to each field write a comment: meaning, unit, normal range. Do not write a gameplay number in other files. Allowed in logic: 0, 1, 2, -1 and math constants.

3\. Content first. Things the player meets (enemies, items, weapons, shop goods, waves) are catalog entries. One entry is one file in src/shared/Catalog/<Category>/. An entry is data only. To add a thing, add one file. Do not edit other files.

4\. Variants are for behavior only. An entry names a variant by id and gives parameters. A variant is one small module in src/shared/Variants/. Use the interface in CONTRACT.md. A registry finds variants by file name.

5\. Default look is built from style fields in the entry or in Config. If CONTRACT.md names a model folder and a model with the entry id is in it, use that model instead of the default look.

6\. Validate at load. The loader checks every entry. For a bad entry, print one clear message with the file name and the field. Other entries must still load.

7\. Line 1 of every file is --!strict. The header block comment starts on line 2. Mark each value a person should edit with the comment -- EDIT:.

8\. Names are fixed once. Use the names in CONTRACT.md exactly. If a name is not listed, choose it once in a foundation module and use it everywhere. Never rename it. Never use two names for one thing.

9\. Share only through the foundation modules (Config, catalogs, registry, shared types). Do not read the internals of another feature's file.

10\. Keep the core simple. Write comments for a person who will edit it by hand.

11\. One catalog test covers every entry of a catalog. Do not write a test for each entry.



HEADER (a block comment that starts on line 2 of every .luau file you write):

\--!strict

\--\[\[

FILE: <path of this file>

OWNER TASK: <id of the task that writes it>

KIND: <core | values | catalog | variant | test | build>

PURPOSE: <one sentence>

USES: <modules this file reads, or none>

VALUES USED: <names only, with no "Config." prefix, separated by commas, or none>

HOW TO CHANGE: <one or two sentences>

HOW TO ADD: <one or two sentences, or none>

]]

