# toheart-english
English translation of To Heart's original 1997 release on PC. Based on Her-Saki's initial translation and reverse-engineering work.

## Installation Instructions

Head over to the Releases tab and grab the [Latest](https://github.com/MultiHMX-12/toheart-english/releases/latest) available.
The .exe installer has been tested to work on both Windows 10 and a Linux distribution through Wine. 
If for some reason the executable doesn't work for you, the patched files are bundled as a .zip with the manual installation instructions in a `readme.txt` file.

**NOTE**: The noCD patch will use `_inmm` to load the music from your local soundtrack. Each track will need to start with its number, such as:

```
01 Leaf Logo
02 Brand New Heart (Opening Theme)
03 What's Your Name
04 Fresh Grasslands
05 Sunshine Day
06 Carried on a Spring Breeze
07 Tokimeki Sympathy
08 Your Profile (Akari Kamigishi)
09 The Girl is Elegant (Serika Kurusugawa)
10 Melancholy Girl (Tomoko Hoshina)
11 My Friend (Shiho Nagaoka)
12 A Sunny Peace Sign (Aoi Matsubara)
13 Dreaming Robot (HMX-12 Multi)
14 Unspoken Strength (Kotone Himekawa)
15 Smiling (Remmy Miyauchi)
16 How Pleasant!
17 DOTA BATA
18 How Uncool....
19 Setting Sun
20 Sparkle
21 Call
22 Technical Power
23 Brand New Heart (Karaoke)
24 'Kizuato' Cinema
25 Sebastian
26 Nagase Development Official
27 The Witch's Secret Power
28 Strain
29 An Afternoon Just For Us
30 Eternal Love
31 French Kiss
32 Brand New Heart (Music Box)
33 The Wind Gave Us Respite
34 New Premonition (Ending Theme)
```

The Leaf jingle isn't included in the official release, but even a YouTube rip would do the job.

Once you're done, make sure you run `_inmmcnf.exe` at least once to generate the registry entries the program seeks.

## Building

The tools in `tools/` rebuild the patch from your own 1997 To Heart CD; no translated text is included. See [tools/README.md](tools/README.md).

## Credits

* Her-Saki's [toheart-tools](https://github.com/Her-Saki/toheart-tools), [TH-Repack-Tools](https://github.com/Her-Saki/TH-Repack-Tools) and [ScriptDatabase](https://github.com/Her-Saki/ScriptDatabase) repositories for the tooling and initial translation pass.
* irori for [_inmm](https://cryo.jp/_inmm/)
* NSIS for the easy to use [Installer Maker](https://nsis.sourceforge.io/)
