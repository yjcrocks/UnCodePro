// Load all eight files into one private collection. No system installation.
// cl /std:c++17 /EHsc /utf-8 tests\native\directwrite.cpp dwrite.lib
#include <windows.h>
#include <dwrite_3.h>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cwchar>

#define CHECK(test) do { if (!(test)) { \
    fprintf(stderr, "DirectWrite line %d: %s\n", __LINE__, #test); exit(1); \
} } while (0)
#define HR(call) do { HRESULT result = (call); if (FAILED(result)) { \
    fprintf(stderr, "DirectWrite line %d: %s returned %08lx\n", __LINE__, #call, result); exit(1); \
} } while (0)

constexpr int blocks = 28;
constexpr float em = 20.0f;

// Capture what DirectWrite actually draws. Fail if a glyph comes from
// fallback, has a different ID, moves off its baseline, or advances off-grid.
class Probe final : public IDWriteTextRenderer {
public:
    IDWriteFontFace *face;
    UINT16 expected[blocks + 2];
    UINT32 count = 0;
    Probe(IDWriteFontFace *font, const UINT32 *chars) : face(font) {
        HR(face->GetGlyphIndices(chars, blocks + 2, expected));
    }
    HRESULT STDMETHODCALLTYPE QueryInterface(REFIID id, void **out) override {
        if (id == __uuidof(IUnknown) || id == __uuidof(IDWritePixelSnapping) ||
            id == __uuidof(IDWriteTextRenderer)) {
            *out = static_cast<IDWriteTextRenderer *>(this);
            AddRef();
            return S_OK;
        }
        *out = nullptr;
        return E_NOINTERFACE;
    }
    ULONG STDMETHODCALLTYPE AddRef() override { return 2; }
    ULONG STDMETHODCALLTYPE Release() override { return 1; }
    HRESULT STDMETHODCALLTYPE IsPixelSnappingDisabled(void *, BOOL *p) override {
        *p = TRUE; return S_OK;
    }
    HRESULT STDMETHODCALLTYPE GetCurrentTransform(void *, DWRITE_MATRIX *m) override {
        *m = {1, 0, 0, 1, 0, 0}; return S_OK;
    }
    HRESULT STDMETHODCALLTYPE GetPixelsPerDip(void *, FLOAT *p) override {
        *p = 1; return S_OK;
    }
    HRESULT STDMETHODCALLTYPE DrawGlyphRun(void *, FLOAT x, FLOAT, DWRITE_MEASURING_MODE,
        const DWRITE_GLYPH_RUN *run, const DWRITE_GLYPH_RUN_DESCRIPTION *, IUnknown *) override {
        CHECK(run->fontFace == face);
        for (UINT32 i = 0; i < run->glyphCount; ++i, ++count) {
            CHECK(count < blocks + 2);
            CHECK(expected[count] != 0 && expected[count] == run->glyphIndices[i]);
            float pos = count ? (count * 2 - 1) * 12.0f : 0.0f;
            CHECK(fabsf(x - pos) < .01f);
            float advance = (count == 0 || count == blocks + 1) ? 12.0f : 24.0f;
            CHECK(fabsf(run->glyphAdvances[i] - advance) < .001f);
            if (run->glyphOffsets) {
                CHECK(run->glyphOffsets[i].advanceOffset == 0);
                CHECK(run->glyphOffsets[i].ascenderOffset == 0);
            }
            x += run->glyphAdvances[i];
        }
        return S_OK;
    }
    HRESULT STDMETHODCALLTYPE DrawUnderline(void *, FLOAT, FLOAT, const DWRITE_UNDERLINE *,
                                            IUnknown *) override { return E_NOTIMPL; }
    HRESULT STDMETHODCALLTYPE DrawStrikethrough(void *, FLOAT, FLOAT, const DWRITE_STRIKETHROUGH *,
                                                IUnknown *) override { return E_NOTIMPL; }
    HRESULT STDMETHODCALLTYPE DrawInlineObject(void *, FLOAT, FLOAT, IDWriteInlineObject *,
                                               BOOL, BOOL, IUnknown *) override { return E_NOTIMPL; }
};

void checkFace(IDWriteFactory *factory, IDWriteFontCollection *collection,
               const wchar_t *family, DWRITE_FONT_WEIGHT weight) {
    UINT32 index;
    BOOL found;
    HR(collection->FindFamilyName(family, &index, &found));
    CHECK(found);
    IDWriteFontFamily *group;
    HR(collection->GetFontFamily(index, &group));
    // The collection can include synthesized oblique faces.
    UINT32 real = 0;
    for (UINT32 i = 0; i < group->GetFontCount(); ++i) {
        IDWriteFont *entry;
        HR(group->GetFont(i, &entry));
        if (entry->GetSimulations() == DWRITE_FONT_SIMULATIONS_NONE) ++real;
        entry->Release();
    }
    CHECK(real == 2);
    IDWriteFont *font;
    HR(group->GetFirstMatchingFont(weight, DWRITE_FONT_STRETCH_NORMAL, DWRITE_FONT_STYLE_NORMAL, &font));
    CHECK(font->GetWeight() == weight && font->GetSimulations() == DWRITE_FONT_SIMULATIONS_NONE);
    IDWriteFont1 *props;
    HR(font->QueryInterface(IID_PPV_ARGS(&props)));
    CHECK(props->IsMonospacedFont());
    IDWriteFontFace *face;
    HR(font->CreateFontFace(&face));
    IDWriteTextFormat *format;
    HR(factory->CreateTextFormat(family, collection, weight, DWRITE_FONT_STYLE_NORMAL,
                                 DWRITE_FONT_STRETCH_NORMAL, em, L"ko-KR", &format));
    for (int lv = 0; lv < 399; ++lv) {
        UINT32 expected[blocks + 2] = {L'A'};
        wchar_t nfc[blocks + 2] = {L'A'}, nfd[blocks * 3 + 2] = {L'A'};
        int length = 1;
        for (int t = 0; t < blocks; ++t) {
            expected[t + 1] = nfc[t + 1] = wchar_t(0xAC00 + lv * 28 + t);
            nfd[length++] = wchar_t(0x1100 + lv / 21);
            nfd[length++] = wchar_t(0x1161 + lv % 21);
            if (t) nfd[length++] = wchar_t(0x11A7 + t);
        }
        expected[blocks + 1] = nfc[blocks + 1] = nfd[length++] = L'9';
        for (int form = 0; form < 2; ++form) {
            IDWriteTextLayout *layout;
            HR(factory->CreateTextLayout(form ? nfd : nfc, form ? length : blocks + 2,
                                         format, 1000, 100, &layout));
            Probe probe(face, expected);
            HR(layout->Draw(nullptr, &probe, 0, 0));
            CHECK(probe.count == blocks + 2);
            layout->Release();
        }
    }
    format->Release(); face->Release(); props->Release(); font->Release(); group->Release();
    printf("%ls %d: fixed pitch, 11172 NFC/NFD pairs at 12:24 px\n", family, (int)weight);
}

int main() {
    IDWriteFactory3 *factory;
    HR(DWriteCreateFactory(DWRITE_FACTORY_TYPE_ISOLATED, __uuidof(IDWriteFactory3),
                           reinterpret_cast<IUnknown **>(&factory)));
    IDWriteFontSetBuilder *builder;
    HR(factory->CreateFontSetBuilder(&builder));
    WIN32_FIND_DATAW data;
    HANDLE search = FindFirstFileW(L"dist\\desktop\\*.ttf", &data);
    CHECK(search != INVALID_HANDLE_VALUE);
    do {
        wchar_t rel[MAX_PATH], path[MAX_PATH];
        swprintf(rel, MAX_PATH, L"dist\\desktop\\%ls", data.cFileName);
        DWORD len = GetFullPathNameW(rel, MAX_PATH, path, nullptr);
        CHECK(len > 0 && len < MAX_PATH);
        IDWriteFontFaceReference *ref;
        HR(factory->CreateFontFaceReference(path, nullptr, 0, DWRITE_FONT_SIMULATIONS_NONE, &ref));
        HR(builder->AddFontFaceReference(ref));
        ref->Release();
    } while (FindNextFileW(search, &data));
    FindClose(search);
    IDWriteFontSet *set;
    HR(builder->CreateFontSet(&set));
    CHECK(set->GetFontCount() == 8);
    IDWriteFontCollection1 *collection;
    HR(factory->CreateFontCollectionFromFontSet(set, &collection));
    CHECK(collection->GetFontFamilyCount() == 4);
    const wchar_t *families[] = {L"UnCodePro", L"UnCodePro Serif", L"UnCodePro NF", L"UnCodePro Serif NF"};
    for (auto family : families) {
        checkFace(factory, collection, family, DWRITE_FONT_WEIGHT_NORMAL);
        checkFace(factory, collection, family, DWRITE_FONT_WEIGHT_BOLD);
    }
    collection->Release(); set->Release(); builder->Release(); factory->Release();
}
