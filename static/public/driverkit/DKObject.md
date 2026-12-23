# DKObject — Reference-Counted Base Class

Header: `<driverkit/DKObject.h>`

## Overview

`DKObject` is the root base class for all DriverKit objects. It provides **intrusive reference counting** (retain/release), similar to Apple IOKit's `OSObject` or Objective-C's `NSObject`.

Every DriverKit object starts with a retain count of 1 at construction.

## Class Definition

```cpp
namespace dk {

class DKObject {
public:
    DKObject();
    virtual ~DKObject();

    void retain();
    void release();
    int  retainCount() const;

    virtual const char *getClassName() const;

protected:
    virtual void free();
};

}
```

## Methods

### retain()

Increment the reference count by 1 (atomic, relaxed ordering).

### release()

Decrement the reference count by 1 (atomic, acquire-release). When the count reaches zero:
1. `free()` is called (override for cleanup)
2. `delete this` is called

### retainCount()

Return the current reference count. Useful for debugging only.

### getClassName()

Return the class name as a C string. Override in subclasses:

```cpp
const char *getClassName() const override { return "MyDriver"; }
```

### free()

Called when the reference count reaches zero, before the destructor. Override to release resources that depend on the object still being partially valid:

```cpp
void free() override {
    // cleanup resources
    DKObject::free();  // call super
}
```

## DKPtr\<T\> — Smart Pointer

A RAII wrapper for `DKObject*` that automatically calls `retain()` and `release()`:

```cpp
template <typename T>
class DKPtr {
public:
    DKPtr();                              // null
    explicit DKPtr(T *p, bool retain = true);
    DKPtr(const DKPtr &o);               // retains
    DKPtr(DKPtr &&o) noexcept;           // moves
    ~DKPtr();                             // releases

    DKPtr &operator=(const DKPtr &o);
    DKPtr &operator=(DKPtr &&o) noexcept;

    T *get() const;
    T *operator->() const;
    T &operator*() const;
    explicit operator bool() const;
    void reset(T *p = nullptr, bool retain = true);
};
```

### DKMakePtr\<T\>

Convenience: create a new object with retain count 1, wrapped in `DKPtr`:

```cpp
auto dict = DKMakePtr<DKDictionary>();
dict->setString("key", "value");
// automatically released when dict goes out of scope
```

## Example

```cpp
class MyObject : public DKObject {
public:
    const char *getClassName() const override { return "MyObject"; }

protected:
    void free() override {
        printf("MyObject freed!\n");
        DKObject::free();
    }
};

// Manual retain/release
MyObject *obj = new MyObject();  // refcount = 1
obj->retain();                    // refcount = 2
obj->release();                   // refcount = 1
obj->release();                   // refcount = 0 → free() → delete

// Smart pointer (preferred)
{
    auto ptr = DKMakePtr<MyObject>();   // refcount = 1
    ptr->retain();                       // refcount = 2
    ptr->release();                      // refcount = 1
}   // ptr destructor → release() → refcount = 0 → freed
```

## Thread Safety

`retain()` and `release()` are **atomic** and safe to call from any thread. The ref count uses `std::atomic<int>` with appropriate memory ordering:
- `retain()`: relaxed
- `release()`: acquire-release (ensures all prior writes are visible before `free()`)
