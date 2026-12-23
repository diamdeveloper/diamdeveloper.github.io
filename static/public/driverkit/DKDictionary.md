# DKDictionary — Property Dictionary

Header: `<driverkit/DKDictionary.h>`

## Overview

`DKDictionary` is an IORegistry-style key-value store for driver metadata, configuration, and matching. Every `DKService` has a property dictionary.

Supports five value types: **bool**, **int64**, **double**, **string**, and **binary data**.

## Class Definition

```cpp
namespace dk {

class DKDictionary : public DKObject {
public:
    // Setters
    void setBool(const std::string &key, bool val);
    void setNumber(const std::string &key, int64_t val);
    void setDouble(const std::string &key, double val);
    void setString(const std::string &key, const std::string &val);
    void setData(const std::string &key, const void *data, size_t len);

    // Getters (return default if missing or wrong type)
    bool        getBool(const std::string &key, bool def = false) const;
    int64_t     getNumber(const std::string &key, int64_t def = 0) const;
    double      getDouble(const std::string &key, double def = 0.0) const;
    std::string getString(const std::string &key,
                          const std::string &def = "") const;
    std::vector<uint8_t> getData(const std::string &key) const;

    // Utilities
    bool   hasKey(const std::string &key) const;
    void   removeKey(const std::string &key);
    size_t count() const;
    std::vector<std::string> allKeys() const;

    // Matching
    bool matchesDict(const DKDictionary &match) const;

    // Merge
    void merge(const DKDictionary &other);
};

}
```

## Typed Access

Getters return the **default value** if the key is missing or the stored type doesn't match:

```cpp
auto dict = DKMakePtr<DKDictionary>();

dict->setString("vendor", "diamSystems");
dict->setNumber("version", 2);
dict->setBool("enabled", true);

dict->getString("vendor");          // "diamSystems"
dict->getString("missing", "n/a");  // "n/a"
dict->getNumber("version");         // 2
dict->getNumber("vendor");          // 0 (wrong type → default)
dict->getBool("enabled");           // true
```

## Binary Data

```cpp
uint8_t key_bytes[32] = { /* ... */ };
dict->setData("encryption_key", key_bytes, 32);

auto data = dict->getData("encryption_key");
// data is std::vector<uint8_t> with 32 bytes
```

## Matching

`matchesDict()` checks if every key in the match dictionary exists in this dictionary with the same value. Used for driver matching (like IOKit's matching dictionaries):

```cpp
DKDictionary match;
match.setString("vendor", "diamSystems");
match.setNumber("version", 2);

DKDictionary props;
props.setString("vendor", "diamSystems");
props.setNumber("version", 2);
props.setString("extra", "info");

props.matchesDict(match);  // true — all match keys present with same values
```

## Merging

```cpp
DKDictionary base;
base.setString("name", "my-driver");
base.setNumber("version", 1);

DKDictionary override;
override.setNumber("version", 2);
override.setBool("debug", true);

base.merge(override);
// base now has: name="my-driver", version=2, debug=true
```

## In DKService

Every service has a property dictionary:

```cpp
class MyDriver : public DKService {
    bool start() override {
        setProperty("vendor", "diamSystems");
        setProperty("version", (int64_t)1);
        setProperty("ready", true);

        auto vendor = getStringProperty("vendor");
        auto ver = getNumberProperty("version");

        DKDictionary *props = getProperties();
        auto keys = props->allKeys();
        return true;
    }
};
```
