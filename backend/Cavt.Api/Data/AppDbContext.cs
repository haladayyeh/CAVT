using System.Text.RegularExpressions;
using Cavt.Api.Models;
using Microsoft.EntityFrameworkCore;

namespace Cavt.Api.Data;

public class AppDbContext(DbContextOptions<AppDbContext> options) : DbContext(options)
{
    public DbSet<User> Users => Set<User>();
    public DbSet<Document> Documents => Set<Document>();
    public DbSet<PendingAction> PendingActions => Set<PendingAction>();
    public DbSet<AuditEntry> AuditLog => Set<AuditEntry>();

    // db/init.sql ar_normalize(): same Arabic/English normalization for title search as for full text.
    [DbFunction("ar_normalize", IsBuiltIn = false)]
    public static string ArNormalize(string text) => throw new NotSupportedException("SQL only");

    protected override void OnModelCreating(ModelBuilder mb)
    {
        mb.HasDbFunction(typeof(AppDbContext).GetMethod(nameof(ArNormalize))!).HasName("ar_normalize").HasSchema(null);
        mb.Entity<User>().ToTable("users");
        mb.Entity<Document>().ToTable("documents");
        mb.Entity<PendingAction>().ToTable("pending_actions");
        mb.Entity<AuditEntry>().ToTable("audit_log");

        mb.Entity<PendingAction>().Property(a => a.Payload).HasColumnType("jsonb");
        mb.Entity<PendingAction>().Property(a => a.FinalPayload).HasColumnType("jsonb");
        mb.Entity<AuditEntry>().Property(a => a.Details).HasColumnType("jsonb");

        // C# PascalCase -> Postgres snake_case
        foreach (var entity in mb.Model.GetEntityTypes())
            foreach (var prop in entity.GetProperties())
                prop.SetColumnName(Regex.Replace(prop.Name, "([a-z0-9])([A-Z])", "$1_$2").ToLowerInvariant());
    }
}
