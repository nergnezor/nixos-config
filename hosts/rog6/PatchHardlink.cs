using System.IO;
using System.Linq;
using Mono.Cecil;

class PatchHardlink
{
    static void Main(string[] args)
    {
        using (var module = ModuleDefinition.ReadModule(args[0]))
        {
            var link = module.GetTypes().SelectMany(type => type.Methods).Single(method =>
                method.IsPInvokeImpl && method.PInvokeInfo.EntryPoint == "link" &&
                method.PInvokeInfo.Module.Name == "libc");
            var wd = new ModuleReference("/data/data/com.termux.nix/files/home/rog-services/arr/wd-live.so");
            module.ModuleReferences.Add(wd);
            link.PInvokeInfo.Module = wd;
            using (var output = new FileStream(args[1], FileMode.CreateNew, FileAccess.ReadWrite))
                module.Write(output);
        }
    }
}
