#!/bin/bash
# Four small experiments with Blood. Every line printed comes from the real compiler.
blood new app >/dev/null && cd app || exit 1
checks() { blood check --self-profile 2>&1 | grep -o '[0-9]* checks, [0-9]* producers' | head -1; }

cat > main.blood <<'X'
namespace app

pub fn base(x: u64) -> u64 { x + 1 }

pub fn middle(x: u64) -> u64 { base(x) * 2 }

pub fn other(x: u64) -> u64 { x * 5 }

pub fn main() needs { std.sys.Stdio } fails { std.sys.IoError } {
    std.sys.Stdio.write_out("${middle(3)} ${other(2)}\n")?
}
X
echo "1. First check of four functions:        $(checks)"
sed -i 's/x + 1/x + 2/' main.blood
echo "2. After a change INSIDE base():          $(checks)"
sed -i 's/base(x: u64) -> u64 { x + 2 }/base(x: u32) -> u32 { x + 2 }/' main.blood
echo "3. After base() changes its PROMISE, the function that calls it is refused:"
blood check 2>&1 | head -2
cat > main.blood <<'X'
namespace app

fn load_settings() -> str fails { std.sys.IoError } {
    std.sys.Fs.read_text("passwords.txt")?
}

pub fn main() needs { std.sys.Stdio } fails { std.sys.IoError } {
    std.sys.Stdio.write_out(load_settings()?)?
}
X
echo "4. A function that opens a file without saying so:"
blood check 2>&1 | head -1
