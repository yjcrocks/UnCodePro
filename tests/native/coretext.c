// clang tests/native/coretext.c -framework CoreText -framework CoreFoundation -o coretext
// A process-local collection keeps this test independent of installed fonts.
#include <CoreFoundation/CoreFoundation.h>
#include <CoreText/CoreText.h>
#include <math.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static const char *currentFace, *currentForm;
static int first;

#define CHECK(test) do { if (!(test)) { \
    fprintf(stderr, "Core Text %s %s U+%04X line %d: %s\n", \
            currentFace, currentForm, first, __LINE__, #test); exit(1); \
} } while (0)

static void checkLine(CTFontRef font, CFStringRef text, const CGGlyph expected[30]) {
    const void *key = kCTFontAttributeName;
    const void *value = font;
    CFDictionaryRef attrs = CFDictionaryCreate(NULL, &key, &value, 1,
        &kCFTypeDictionaryKeyCallBacks, &kCFTypeDictionaryValueCallBacks);
    CFAttributedStringRef str = CFAttributedStringCreate(NULL, text, attrs);
    CTLineRef line = CTLineCreateWithAttributedString(str);
    CFArrayRef runs = CTLineGetGlyphRuns(line);
    CFStringRef name = CTFontCopyPostScriptName(font);
    CFIndex total = 0;
    for (CFIndex i = 0; i < CFArrayGetCount(runs); ++i) {
        CTRunRef run = (CTRunRef)CFArrayGetValueAtIndex(runs, i);
        CTFontRef actual = CFDictionaryGetValue(CTRunGetAttributes(run), kCTFontAttributeName);
        CFStringRef used = CTFontCopyPostScriptName(actual);
        if (!CFEqual(name, used)) CFShow(used);
        CHECK(CFEqual(name, used));
        CFRelease(used);
        CFIndex n = CTRunGetGlyphCount(run);
        CHECK(n + total <= 30);
        CGGlyph glyphs[30];
        CGSize advances[30];
        CGPoint positions[30];
        CTRunGetGlyphs(run, CFRangeMake(0, n), glyphs);
        CTRunGetAdvances(run, CFRangeMake(0, n), advances);
        CTRunGetPositions(run, CFRangeMake(0, n), positions);
        for (CFIndex j = 0; j < n; ++j, ++total) {
            double width = (total == 0 || total == 29) ? 12 : 24;
            double x = (total == 0) ? 0 : 12 + 24 * (total - 1);
            if (glyphs[j] != expected[total] || fabs(advances[j].width - width) >= 0.01 ||
                fabs(positions[j].x - x) >= 0.01 || fabs(positions[j].y) >= 0.01) {
                fprintf(stderr, "index %ld: glyph %u/%u, advance %g/%g, x %g/%g, y %g\n",
                        total, glyphs[j], expected[total], advances[j].width, width,
                        positions[j].x, x, positions[j].y);
            }
            CHECK(glyphs[j] && glyphs[j] == expected[total]);
            CHECK(fabs(advances[j].width - width) < 0.01);
            CHECK(fabs(positions[j].x - x) < 0.01 && fabs(positions[j].y) < 0.01);
        }
    }
    CHECK(total == 30);
    CFRelease(name); CFRelease(line); CFRelease(str); CFRelease(attrs);
}

static void checkFace(const char *family, int bold) {
    char stem[80], path[128];
    char *dst = stem;
    for (const char *p = family; *p; ++p) if (*p != ' ') *dst++ = *p;
    strcpy(dst, bold ? "-Bold" : "-Regular");
    currentFace = stem;
    currentForm = "registration";
    first = 0;
    snprintf(path, sizeof(path), "dist/desktop/%s.ttf", stem);
    char *absolute = realpath(path, NULL);
    CHECK(absolute != NULL);
    CFURLRef url = CFURLCreateFromFileSystemRepresentation(NULL, (const UInt8 *)absolute,
                                                          strlen(absolute), false);
    free(absolute);
    CFErrorRef error = NULL;
    if (!CTFontManagerRegisterFontsForURL(url, kCTFontManagerScopeProcess, &error)) {
        if (error) CFShow(error);
        fprintf(stderr, "Could not register %s\n", stem);
        exit(1);
    }
    CFStringRef ps = CFStringCreateWithCString(NULL, stem, kCFStringEncodingASCII);
    CFStringRef group = CFStringCreateWithCString(NULL, family, kCFStringEncodingASCII);
    CTFontRef font = CTFontCreateWithName(ps, 20.0, NULL);
    CFStringRef actualPS = CTFontCopyPostScriptName(font);
    CFStringRef actualGroup = CTFontCopyFamilyName(font);
    CHECK(CFEqual(ps, actualPS) && CFEqual(group, actualGroup));
    CTFontSymbolicTraits traits = CTFontGetSymbolicTraits(font);
    CHECK((traits & kCTFontMonoSpaceTrait) != 0);
    CHECK(((traits & kCTFontBoldTrait) != 0) == bold);
    for (int lv = 0; lv < 399; ++lv) {
        first = 0xAC00 + lv * 28;
        currentForm = "NFC";
        UniChar chars[30] = {'A'};
        for (int t = 0; t < 28; ++t) chars[t + 1] = first + t;
        chars[29] = '9';
        CGGlyph glyphs[30];
        CHECK(CTFontGetGlyphsForCharacters(font, chars, glyphs, 30));
        CFStringRef nfc = CFStringCreateWithCharacters(NULL, chars, 30);
        CFMutableStringRef nfd = CFStringCreateMutableCopy(NULL, 0, nfc);
        CFStringNormalize(nfd, kCFStringNormalizationFormD);
        CHECK(CFStringGetLength(nfd) == 85);
        checkLine(font, nfc, glyphs);
        currentForm = "NFD";
        checkLine(font, nfd, glyphs);
        CFRelease(nfd); CFRelease(nfc);
    }
    printf("%s: fixed pitch, 11172 NFC/NFD pairs at 12:24 px\n", stem);
    CFRelease(actualPS); CFRelease(actualGroup); CFRelease(ps); CFRelease(group);
    CFRelease(font); CFRelease(url);
}

int main(void) {
    const char *families[] = {"UnCodePro", "UnCodePro Serif", "UnCodePro NF", "UnCodePro Serif NF"};
    for (int i = 0; i < 4; ++i) {
        checkFace(families[i], 0);
        checkFace(families[i], 1);
    }
    return 0;
}
